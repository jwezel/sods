/* Freestanding hex11 assembler: read hex11 on stdin, write bytes on stdout.
   hex10 plus .object/.global/.extern and a relocation table. */
typedef long i64;
typedef unsigned long u64;
typedef unsigned char u8;
typedef unsigned int u32;

#define MAX_LABELS 256
#define MAX_NAME 64
#define MAX_INPUT (1u << 20)
#define MAX_OUTPUT (1u << 20)
#define MAX_INCLUDE (1u << 16)
#define MAX_DEPTH 8
#define MAX_RELOCS 4096

static char input[MAX_INPUT];
static long input_length;
static char expanded[MAX_INPUT];
static long expanded_length;
static char include_buffers[MAX_DEPTH + 1][MAX_INCLUDE];
static char include_path[512];
static u8 output[MAX_OUTPUT];
static long out_len;
static char label_names[MAX_LABELS][MAX_NAME];
static long label_lengths[MAX_LABELS];
static long label_offsets[MAX_LABELS];
static int label_absolute[MAX_LABELS];
static int label_ready[MAX_LABELS];
static char *label_expr[MAX_LABELS];
static long label_expr_length[MAX_LABELS];
static long label_location[MAX_LABELS];
static int label_external[MAX_LABELS];
static int label_global[MAX_LABELS];
static long label_count;
static long dot;
static int object_mode;
static int pending_global_count;
static char *pending_globals[MAX_LABELS];
static long pending_global_lengths[MAX_LABELS];
static long reloc_offsets[MAX_RELOCS];
static long reloc_symbols[MAX_RELOCS];
static int reloc_kinds[MAX_RELOCS];
static long reloc_count;
static u8 object_output[MAX_OUTPUT];
static long object_length;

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
  input_length = total;
}

static int is_space(char c) {
  return c == ' ' || c == '\t' || c == '\r';
}

static void append_expanded(char *data, long length) {
  if (expanded_length + length > (long)sizeof(expanded))
    die("expanded input too large\n");
  long i;
  for (i = 0; i < length; i++) expanded[expanded_length + i] = data[i];
  expanded_length += length;
}

static void read_include(char *path, long length, int depth, long *size) {
  if (length <= 0 || length >= (long)sizeof(include_path))
    die("invalid include path\n");
  long i;
  for (i = 0; i < length; i++) include_path[i] = path[i];
  include_path[length] = 0;
  i64 fd = sys3(2, (i64)include_path, 0, 0);
  if (fd < 0) die("cannot open include\n");
  long total = 0;
  while (total < MAX_INCLUDE) {
    long count = sys3(0, fd, (i64)(include_buffers[depth] + total),
                      MAX_INCLUDE - total);
    if (count < 0) die("include read error\n");
    if (count == 0) break;
    total += count;
  }
  if (total == MAX_INCLUDE) die("include too large\n");
  sys3(3, fd, 0, 0);
  *size = total;
}

static void expand_source(char *start, long length, int depth) {
  if (depth > MAX_DEPTH) die("include depth exceeded\n");
  char *p = start;
  char *end = start + length;
  while (p < end) {
    char *line = p;
    while (p < end && *p != '\n') p++;
    long line_length = p - line;
    char *q = line;
    char *q_end = line + line_length;
    while (q < q_end && is_space(*q)) q++;
    int include = 0;
    if (q_end - q >= 9 && q[0] == '.' && q[1] == 'i' && q[2] == 'n' &&
        q[3] == 'c' && q[4] == 'l' && q[5] == 'u' && q[6] == 'd' &&
        q[7] == 'e' && is_space(q[8]))
      include = 1;
    if (include) {
      q += 8;
      while (q < q_end && is_space(*q)) q++;
      if (q >= q_end || *q != '"') die("invalid include\n");
      q++;
      char *path = q;
      while (q < q_end && *q != '"') q++;
      if (q >= q_end) die("invalid include\n");
      long include_size = 0;
      read_include(path, q - path, depth, &include_size);
      expand_source(include_buffers[depth], include_size, depth + 1);
    } else {
      append_expanded(line, line_length);
      if (p < end) append_expanded("\n", 1);
    }
    if (p < end) p++;
  }
}

static void prepare_input(void) {
  expanded_length = 0;
  expand_source(input, input_length, 0);
  if (expanded_length > (long)sizeof(input)) die("expanded input too large\n");
  long i;
  for (i = 0; i < expanded_length; i++) input[i] = expanded[i];
  input_length = expanded_length;
  input[input_length] = 0;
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

static i64 resolve_value(char *text, long length);

static i64 symbol_value(long index) {
  if (!label_absolute[index]) return 0x400000 + label_offsets[index];
  if (label_ready[index] == 2) die("circular symbol reference\n");
  if (label_ready[index] == 1) return (i64)label_offsets[index];
  label_ready[index] = 2;
  long saved = dot;
  dot = label_location[index];
  i64 value = resolve_value(label_expr[index], label_expr_length[index]);
  dot = saved;
  label_offsets[index] = (long)value;
  label_ready[index] = 1;
  return value;
}

static long find_label(char *name, long length) {
  long index = find_symbol(name, length);
  if (index < 0 || label_absolute[index] || label_external[index]) return -1;
  return label_offsets[index];
}

static void add_equ(char *name, long length, char *expression,
                     long expression_length, long location) {
  if (length <= 0 || length >= MAX_NAME) die("invalid symbol\n");
  if (label_count >= MAX_LABELS) die("too many symbols\n");
  if (find_symbol(name, length) >= 0) die("duplicate symbol\n");
  long i;
  for (i = 0; i < length; i++) label_names[label_count][i] = name[i];
  label_lengths[label_count] = length;
  label_offsets[label_count] = 0;
  label_absolute[label_count] = 1;
  label_ready[label_count] = 0;
  label_expr[label_count] = expression;
  label_expr_length[label_count] = expression_length;
  label_location[label_count] = location;
  label_count++;
}

static void add_extern(char *name, long length) {
  if (length <= 0 || length >= MAX_NAME) die("invalid symbol\n");
  if (label_count >= MAX_LABELS) die("too many symbols\n");
  if (find_symbol(name, length) >= 0) die("duplicate symbol\n");
  long i;
  for (i = 0; i < length; i++) label_names[label_count][i] = name[i];
  label_lengths[label_count] = length;
  label_offsets[label_count] = 0;
  label_absolute[label_count] = 0;
  label_external[label_count] = 1;
  label_ready[label_count] = 1;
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
        if (is_directive(token, length, ".object")) {
          if (object_mode) die("duplicate .object\n");
          if (offset != 0) die(".object must precede output\n");
          object_mode = 1;
          continue;
        }
        if (is_directive(token, length, ".extern")) {
          char *name;
          long name_length;
          if (!next_token(&p, q, &name, &name_length))
            die(".extern needs a name\n");
          add_extern(name, name_length);
          continue;
        }
        if (is_directive(token, length, ".global")) {
          char *name;
          long name_length;
          if (!next_token(&p, q, &name, &name_length))
            die(".global needs a name\n");
          if (pending_global_count >= MAX_LABELS) die("too many globals\n");
          pending_globals[pending_global_count] = name;
          pending_global_lengths[pending_global_count] = name_length;
          pending_global_count++;
          continue;
        }
        if (is_directive(token, length, ".equ")) {
          if (object_mode) die(".equ is not supported in object mode\n");
          char *name;
          long name_length;
          if (!next_token(&p, q, &name, &name_length))
            die(".equ needs a name\n");
          char *value;
          long value_length;
          long i;
          char *comma = 0;
          for (i = 0; i < name_length; i++)
            if (name[i] == ',') { comma = name + i; break; }
          if (comma) {
            value = comma + 1;
            value_length = name_length - (comma - name) - 1;
            name_length = comma - name;
            if (value_length == 0 &&
                !next_token(&p, q, &value, &value_length))
              die(".equ needs a value\n");
          } else if (!next_token(&p, q, &value, &value_length)) {
            die(".equ needs a value\n");
          }
          add_equ(name, name_length, value, value_length, 0x400000 + offset);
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
  if (length == 1 && text[0] == '.') return dot;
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

static void emit_reloc(char *name, long length, int kind, long width) {
  long index = find_symbol(name, length);
  if (index < 0) die("undefined symbol (declare .extern)\n");
  if (reloc_count >= MAX_RELOCS) die("too many relocations\n");
  reloc_offsets[reloc_count] = out_len;
  reloc_symbols[reloc_count] = index;
  reloc_kinds[reloc_count] = kind;
  reloc_count++;
  long i;
  for (i = 0; i < width; i++) emit(0);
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
        if (is_directive(token, length, ".object")) {
          continue;
        }
        if (is_directive(token, length, ".extern")) {
          char *name;
          long name_length;
          if (!next_token(&p, q, &name, &name_length))
            die(".extern needs a name\n");
          continue;
        }
        if (is_directive(token, length, ".global")) {
          char *name;
          long name_length;
          if (!next_token(&p, q, &name, &name_length))
            die(".global needs a name\n");
          continue;
        }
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
          (void)name;
          (void)name_length;
          (void)value_text;
          (void)value_length;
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
          if (object_mode && !number_text(value_text, value_length))
            die("label expressions are not supported in object mode\n");
          dot = 0x400000 + out_len;
          u64 value = (u64)resolve_value(value_text, value_length);
          if (size == 1) emit((u8)value);
          else if (size == 2) emit_u16((i64)value);
          else if (size == 4) emit_u32((i64)value);
          else emit_u64((i64)value);
        }
      } else if (token[0] == '!') {
        if (object_mode) {
          emit_reloc(token + 1, length - 1, 2, 4);
        } else {
          long target = find_label(token + 1, length - 1);
          if (target < 0) die("undefined label\n");
          emit_u32(target - (out_len + 4));
        }
      } else if (token[0] == '@') {
        if (object_mode) {
          emit_reloc(token + 1, length - 1, 1, 8);
        } else {
          long target = find_label(token + 1, length - 1);
          if (target < 0) die("undefined label\n");
          emit_u64(0x400000 + target);
        }
      } else if (token[0] == '+') {
        if (object_mode) {
          emit_reloc(token + 1, length - 1, 0, 4);
        } else {
          long target = find_label(token + 1, length - 1);
          if (target < 0) die("undefined label\n");
          emit_u32(0x400000 + target);
        }
      } else if (token[0] == '~') {
        if (object_mode) {
          emit_reloc(token + 1, length - 1, 3, 1);
        } else {
          long target = find_label(token + 1, length - 1);
          if (target < 0) die("undefined label\n");
          long displacement = target - (out_len + 1);
          if (displacement < -128 || displacement > 127) die("short jump out of range\n");
          emit((u8)displacement);
        }
      } else {
        if (length != 2 || hex_value(token[0]) < 0 || hex_value(token[1]) < 0)
          die("invalid byte\n");
        emit((u8)((hex_value(token[0]) << 4) | hex_value(token[1])));
      }
    }
  }
  long i;
  for (i = 0; i < label_count; i++)
    if (label_absolute[i]) (void)symbol_value(i);
}

static void put_u16(u8 *at, u32 value) {
  at[0] = (u8)(value & 0xff);
  at[1] = (u8)((value >> 8) & 0xff);
}

static void put_u32(u8 *at, u32 value) {
  at[0] = (u8)(value & 0xff);
  at[1] = (u8)((value >> 8) & 0xff);
  at[2] = (u8)((value >> 16) & 0xff);
  at[3] = (u8)((value >> 24) & 0xff);
}

static void serialize_object(void) {
  long symbol_size = 0;
  long i;
  for (i = 0; i < label_count; i++)
    symbol_size += 2 + label_lengths[i] + 4 + 1;
  long total = 28 + out_len + symbol_size + reloc_count * 9;
  if (total > (long)sizeof(object_output)) die("object too large\n");
  u8 *p = object_output;
  const char *magic = "SODSOBJ1";
  for (i = 0; i < 8; i++) p[i] = (u8)magic[i];
  put_u32(p + 8, (u32)total);
  put_u32(p + 12, (u32)out_len);
  put_u32(p + 16, (u32)label_count);
  put_u32(p + 20, (u32)reloc_count);
  p += 28;
  for (i = 0; i < out_len; i++) *p++ = output[i];
  for (i = 0; i < label_count; i++) {
    put_u16(p, (u32)label_lengths[i]);
    p += 2;
    long j;
    for (j = 0; j < label_lengths[i]; j++) *p++ = (u8)label_names[i][j];
    put_u32(p, (u32)label_offsets[i]);
    p += 4;
    *p++ = (u8)((label_external[i] ? 1 : 0) | (label_global[i] ? 2 : 0));
  }
  for (i = 0; i < reloc_count; i++) {
    put_u32(p, (u32)reloc_offsets[i]);
    p += 4;
    put_u32(p, (u32)reloc_symbols[i]);
    p += 4;
    *p++ = (u8)reloc_kinds[i];
  }
  object_length = p - object_output;
}

static void write_all(void) {
  long offset = 0;
  u8 *data = object_mode ? object_output : output;
  long length = object_mode ? object_length : out_len;
  while (offset < length) {
    long count = sys3(1, 1, (i64)(data + offset), length - offset);
    if (count <= 0) die("write error\n");
    offset += count;
  }
}

void _start(void) {
  read_all();
  prepare_input();
  out_len = 0;
  label_count = 0;
  collect_labels();
  out_len = 0;
  emit_all();
  if (object_mode) {
    long i;
    for (i = 0; i < pending_global_count; i++) {
      long index = find_symbol(pending_globals[i], pending_global_lengths[i]);
      if (index < 0) die("global symbol undefined\n");
      if (label_external[index]) die("cannot export an external\n");
      label_global[index] = 1;
    }
    serialize_object();
  }
  write_all();
  sys3(60, 0, 0, 0);
  for (;;) {}
}
