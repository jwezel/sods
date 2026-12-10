/* Freestanding hex8 assembler: read hex8 on stdin, write bytes on stdout.
   hex7 plus .equ symbols and expression evaluation over them. */
typedef long i64;
typedef unsigned long u64;
typedef unsigned char u8;

#define MAX_LABELS 256
#define MAX_NAME 64
#define MAX_INPUT (1u << 20)
#define MAX_OUTPUT (1u << 20)

static char input[MAX_INPUT];
static u8 output[MAX_OUTPUT];
static long out_len;
static char label_names[MAX_LABELS][MAX_NAME];
static long label_lengths[MAX_LABELS];
static long label_offsets[MAX_LABELS];
static int label_absolute[MAX_LABELS];
static int label_ready[MAX_LABELS];
static long label_count;

static i64 sys3(i64 number, i64 a, i64 b, i64 c) {
  register i64 rax __asm__("rax") = number;
  register i64 rdi __asm__("rdi") = a;
  register i64 rsi __asm__("rsi") = b;
  register i64 rdx __asm__("rdx") = c;
  __asm__ volatile("syscall"
                   : "+r"(rax)
                   : "r"(rdi), "r"(rsi), "r"(rdx)
                   : "rcx", "r11", "memory");
  return rax;
}

static void die(const char *message) {
  long length = 0;
  while (message[length]) length++;
  sys3(1, 2, (i64)message, length);
  sys3(60, 1, 0, 0);
  for (;;) {}
}

static void read_all(void) {
  long total = 0;
  while (total < (long)sizeof(input)) {
    long count = sys3(0, 0, (i64)(input + total), (i64)(sizeof(input) - total));
    if (count < 0) die("read error\n");
    if (count == 0) break;
    total += count;
  }
  if (total == (long)sizeof(input)) die("input too large\n");
  input[total] = 0;
}

static int is_space(char c) {
  return c == ' ' || c == '\t' || c == '\r';
}

static int hex_value(char c) {
  if (c >= '0' && c <= '9') return c - '0';
  if (c >= 'a' && c <= 'f') return c - 'a' + 10;
  if (c >= 'A' && c <= 'F') return c - 'A' + 10;
  return -1;
}

static int next_line(char **cursor, char **start, char **end) {
  char *p = *cursor;
  while (*p == '\n') p++;
  if (!*p) return 0;
  char *s = p;
  while (*p && *p != '\n') p++;
  *start = s;
  *end = p;
  if (*p == '\n') p++;
  *cursor = p;
  return 1;
}

static char *line_end_no_comment(char *start, char *end) {
  char *p = start;
  while (p < end && *p != '#') p++;
  return p;
}

static int next_token(char **cursor, char *end, char **start, long *length) {
  while (*cursor < end && is_space(**cursor)) (*cursor)++;
  if (*cursor >= end) return 0;
  *start = *cursor;
  while (*cursor < end && !is_space(**cursor)) (*cursor)++;
  *length = *cursor - *start;
  return 1;
}

static void trim(char **start, char **end) {
  while (*start < *end && is_space(**start)) (*start)++;
  while (*end > *start && is_space((*end)[-1])) (*end)--;
}

static long find_symbol(char *name, long length) {
  long i;
  for (i = 0; i < label_count; i++) {
    if (label_lengths[i] != length) continue;
    long j;
    int same = 1;
    for (j = 0; j < length; j++)
      if (label_names[i][j] != name[j]) { same = 0; break; }
    if (same) return i;
  }
  return -1;
}

static i64 symbol_value(long index) {
  if (!label_ready[index]) die("forward symbol reference\n");
  if (label_absolute[index]) return (i64)label_offsets[index];
  return 0x400000 + label_offsets[index];
}

static long find_label(char *name, long length) {
  long index = find_symbol(name, length);
  if (index < 0 || label_absolute[index]) return -1;
  return label_offsets[index];
}

static void add_equ(char *name, long length) {
  if (length <= 0 || length >= MAX_NAME) die("invalid symbol\n");
  if (label_count >= MAX_LABELS) die("too many symbols\n");
  if (find_symbol(name, length) >= 0) die("duplicate symbol\n");
  long i;
  for (i = 0; i < length; i++) label_names[label_count][i] = name[i];
  label_lengths[label_count] = length;
  label_offsets[label_count] = 0;
  label_absolute[label_count] = 1;
  label_ready[label_count] = 0;
  label_count++;
}

static void add_label(char *start, char *end) {
  trim(&start, &end);
  long length = end - start;
  if (length <= 0 || length >= MAX_NAME) die("invalid label\n");
  if (label_count >= MAX_LABELS) die("too many labels\n");
  if (find_label(start, length) >= 0) die("duplicate label\n");
  long i;
  for (i = 0; i < length; i++) {
    label_names[label_count][i] = start[i];
  }
  label_lengths[label_count] = length;
  label_offsets[label_count] = out_len;
  label_count++;
}

static u64 parse_number(char *text, long length);
static i64 resolve_value(char *text, long length);
static int number_text(char *text, long length);
static long directive_size(char *name, long length);
static int is_directive(char *name, long length, const char *word);
static long ascii_length(char *text, long length);
static void emit_ascii(char *text, long length);

static void collect_labels(void) {
  char *cursor = input;
  char *start, *end;
  long offset = 0;
  while (next_line(&cursor, &start, &end)) {
    char *line_end = line_end_no_comment(start, end);
    char *p = start;
    char *q = line_end;
    trim(&p, &q);
    if (p == q) continue;
    if (*p == ':') {
      char *name = p + 1;
      char *name_end = q;
      trim(&name, &name_end);
      long length = name_end - name;
      if (length <= 0 || length >= MAX_NAME) die("invalid label\n");
      if (label_count >= MAX_LABELS) die("too many labels\n");
      if (find_symbol(name, length) >= 0) die("duplicate label\n");
      long i;
      for (i = 0; i < length; i++) label_names[label_count][i] = name[i];
      label_lengths[label_count] = length;
      label_offsets[label_count] = offset;
      label_absolute[label_count] = 0;
      label_ready[label_count] = 1;
      label_count++;
      continue;
    }
    while (p < q) {
      while (p < q && is_space(*p)) p++;
      if (p == q) break;
      char *token = p;
      while (p < q && !is_space(*p)) p++;
      long length = p - token;
      if (token[0] == '.') {
        if (is_directive(token, length, ".equ")) {
          char *name;
          long name_length;
          if (!next_token(&p, q, &name, &name_length))
            die(".equ needs a name\n");
          long i;
          char *comma = 0;
          for (i = 0; i < name_length; i++)
            if (name[i] == ',') { comma = name + i; break; }
          if (comma) {
            long after = name_length - (comma - name) - 1;
            name_length = comma - name;
            if (after == 0) {
              char *value;
              long value_length;
              if (!next_token(&p, q, &value, &value_length))
                die(".equ needs a value\n");
            }
          } else {
            char *value;
            long value_length;
            if (!next_token(&p, q, &value, &value_length))
              die(".equ needs a value\n");
          }
          add_equ(name, name_length);
          continue;
        }
        while (p < q && is_space(*p)) p++;
        if (p == q) die("directive needs a value\n");
        char *value = p;
        while (p < q && !is_space(*p)) p++;
        long value_length = p - value;
        if (is_directive(token, length, ".ascii")) {
          offset += ascii_length(value, value_length);
        } else if (is_directive(token, length, ".zero")) {
          offset += (long)parse_number(value, value_length);
        } else if (is_directive(token, length, ".org")) {
          if (value[0] < '0' || value[0] > '9')
            die(".org needs an absolute address\n");
          i64 address = (i64)parse_number(value, value_length);
          if (address < 0x400000) die(".org below image base\n");
          if (address - 0x400000 < offset) die(".org moves backwards\n");
          offset = address - 0x400000;
        } else {
          offset += directive_size(token, length);
        }
      } else if (token[0] == '!') {
        offset += 4;
      } else if (token[0] == '@') {
        offset += 8;
      } else if (token[0] == '+') {
        offset += 4;
      } else if (token[0] == '~') {
        offset += 1;
      } else {
        if (length != 2 || hex_value(token[0]) < 0 || hex_value(token[1]) < 0)
          die("invalid byte\n");
        offset += 1;
      }
    }
  }
  if (offset > (long)sizeof(output)) die("output too large\n");
}

static void emit(u8 byte) {
  if (out_len >= (long)sizeof(output)) die("output too large\n");
  output[out_len++] = byte;
}

static void emit_u64(i64 value) {
  long i;
  for (i = 0; i < 8; i++) emit((u8)((value >> (8 * i)) & 0xff));
}

static void emit_u32(i64 value) {
  emit((u8)(value & 0xff));
  emit((u8)((value >> 8) & 0xff));
  emit((u8)((value >> 16) & 0xff));
  emit((u8)((value >> 24) & 0xff));
}

static u64 parse_number(char *text, long length) {
  u64 value = 0;
  long i = 0;
  if (length <= 0) die("missing number\n");
  if (length >= 2 && text[0] == '0' && (text[1] == 'x' || text[1] == 'X')) {
    i = 2;
    if (i == length) die("invalid number\n");
    for (; i < length; i++) {
      int digit = hex_value(text[i]);
      if (digit < 0) die("invalid number\n");
      value = value * 16 + (u64)digit;
    }
    return value;
  }
  for (; i < length; i++) {
    if (text[i] < '0' || text[i] > '9') die("invalid number\n");
    value = value * 10 + (u64)(text[i] - '0');
  }
  return value;
}

static int number_text(char *text, long length) {
  long i = 0;
  if (length >= 2 && text[0] == '0' && (text[1] == 'x' || text[1] == 'X')) {
    if (length == 2) return 0;
    for (i = 2; i < length; i++)
      if (hex_value(text[i]) < 0) return 0;
    return 1;
  }
  if (length <= 0) return 0;
  for (i = 0; i < length; i++)
    if (text[i] < '0' || text[i] > '9') return 0;
  return 1;
}

static i64 resolve_value(char *text, long length) {
  long i;
  for (i = length - 1; i > 0; i--) {
    if (text[i] != '+' && text[i] != '-') continue;
    if (!number_text(text + i + 1, length - i - 1)) continue;
    i64 base;
    if (number_text(text, i)) base = (i64)parse_number(text, i);
    else {
      long index = find_symbol(text, i);
      if (index < 0) die("undefined symbol\n");
      base = symbol_value(index);
    }
    i64 operand = (i64)parse_number(text + i + 1, length - i - 1);
    return text[i] == '+' ? base + operand : base - operand;
  }
  if (number_text(text, length)) return (i64)parse_number(text, length);
  long index = find_symbol(text, length);
  if (index < 0) die("undefined symbol\n");
  return symbol_value(index);
}

static long directive_size(char *name, long length) {
  if (length != 5) die("unknown directive\n");
  if (name[1] == 'b' && name[2] == 'y' && name[3] == 't' && name[4] == 'e') return 1;
  if (name[1] == 'w' && name[2] == 'o' && name[3] == 'r' && name[4] == 'd') return 2;
  if (name[1] == 'l' && name[2] == 'o' && name[3] == 'n' && name[4] == 'g') return 4;
  if (name[1] == 'q' && name[2] == 'u' && name[3] == 'a' && name[4] == 'd') return 8;
  die("unknown directive\n");
  return 0;
}

static void emit_u16(i64 value) {
  emit((u8)(value & 0xff));
  emit((u8)((value >> 8) & 0xff));
}

static int is_directive(char *name, long length, const char *word) {
  long i = 0;
  while (word[i]) i++;
  if (i != length) return 0;
  for (i = 0; i < length; i++)
    if (name[i] != word[i]) return 0;
  return 1;
}

static long ascii_length(char *text, long length) {
  if (length < 2 || text[0] != '"' || text[length - 1] != '"')
    die("invalid string\n");
  long count = 0;
  long i;
  for (i = 1; i < length - 1; i++) {
    if (text[i] == '\\') {
      i++;
      if (i >= length - 1) die("invalid escape\n");
      if (text[i] == 'x') i += 2;
    }
    count++;
  }
  return count;
}

static void emit_ascii(char *text, long length) {
  long i;
  for (i = 1; i < length - 1; i++) {
    char c = text[i];
    if (c != '\\') {
      emit((u8)c);
      continue;
    }
    i++;
    c = text[i];
    if (c == 'n') emit((u8)'\n');
    else if (c == 't') emit((u8)'\t');
    else if (c == '0') emit(0);
    else if (c == '\\') emit((u8)'\\');
    else if (c == '"') emit((u8)'"');
    else if (c == 'x') {
      int high = hex_value(text[i + 1]);
      int low = hex_value(text[i + 2]);
      if (high < 0 || low < 0) die("invalid hex escape\n");
      emit((u8)((high << 4) | low));
      i += 2;
    } else {
      die("invalid escape\n");
    }
  }
}

static void emit_all(void) {
  char *cursor = input;
  char *start, *end;
  while (next_line(&cursor, &start, &end)) {
    char *line_end = line_end_no_comment(start, end);
    char *p = start;
    char *q = line_end;
    trim(&p, &q);
    if (p == q || *p == ':') continue;
    while (p < q) {
      while (p < q && is_space(*p)) p++;
      if (p == q) break;
      char *token = p;
      while (p < q && !is_space(*p)) p++;
      long length = p - token;
      if (token[0] == '.') {
        if (is_directive(token, length, ".equ")) {
          char *name;
          long name_length;
          if (!next_token(&p, q, &name, &name_length))
            die(".equ needs a name\n");
          char *value_text;
          long value_length;
          char *comma = 0;
          long i;
          for (i = 0; i < name_length; i++)
            if (name[i] == ',') { comma = name + i; break; }
          if (comma) {
            value_text = comma + 1;
            value_length = name_length - (comma - name) - 1;
            name_length = comma - name;
            if (value_length == 0 &&
                !next_token(&p, q, &value_text, &value_length))
              die(".equ needs a value\n");
          } else if (!next_token(&p, q, &value_text, &value_length)) {
            die(".equ needs a value\n");
          }
          long index = find_symbol(name, name_length);
          if (index < 0) die("unknown symbol\n");
          if (!label_absolute[index]) die("cannot redefine a label\n");
          label_offsets[index] = (long)resolve_value(value_text, value_length);
          label_ready[index] = 1;
          continue;
        }
        while (p < q && is_space(*p)) p++;
        if (p == q) die("directive needs a value\n");
        char *value_text = p;
        while (p < q && !is_space(*p)) p++;
        long value_length = p - value_text;
        if (is_directive(token, length, ".ascii")) {
          emit_ascii(value_text, value_length);
        } else if (is_directive(token, length, ".zero")) {
          u64 count = parse_number(value_text, value_length);
          while (count--) emit(0);
        } else if (is_directive(token, length, ".org")) {
          i64 address = (i64)parse_number(value_text, value_length);
          if (address < 0x400000) die(".org below image base\n");
          long target = address - 0x400000;
          if (target < out_len) die(".org moves backwards\n");
          while (out_len < target) emit(0);
        } else {
          long size = directive_size(token, length);
          u64 value = (u64)resolve_value(value_text, value_length);
          if (size == 1) emit((u8)value);
          else if (size == 2) emit_u16((i64)value);
          else if (size == 4) emit_u32((i64)value);
          else emit_u64((i64)value);
        }
      } else if (token[0] == '!') {
        long target = find_label(token + 1, length - 1);
        if (target < 0) die("undefined label\n");
        emit_u32(target - (out_len + 4));
      } else if (token[0] == '@') {
        long target = find_label(token + 1, length - 1);
        if (target < 0) die("undefined label\n");
        emit_u64(0x400000 + target);
      } else if (token[0] == '+') {
        long target = find_label(token + 1, length - 1);
        if (target < 0) die("undefined label\n");
        emit_u32(0x400000 + target);
      } else if (token[0] == '~') {
        long target = find_label(token + 1, length - 1);
        if (target < 0) die("undefined label\n");
        long displacement = target - (out_len + 1);
        if (displacement < -128 || displacement > 127) die("short jump out of range\n");
        emit((u8)displacement);
      } else {
        if (length != 2 || hex_value(token[0]) < 0 || hex_value(token[1]) < 0)
          die("invalid byte\n");
        emit((u8)((hex_value(token[0]) << 4) | hex_value(token[1])));
      }
    }
  }
}

static void write_all(void) {
  long offset = 0;
  while (offset < out_len) {
    long count = sys3(1, 1, (i64)(output + offset), out_len - offset);
    if (count <= 0) die("write error\n");
    offset += count;
  }
}

void _start(void) {
  read_all();
  out_len = 0;
  label_count = 0;
  collect_labels();
  out_len = 0;
  emit_all();
  write_all();
  sys3(60, 0, 0, 0);
  for (;;) {}
}
