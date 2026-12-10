/* Freestanding hex3 assembler: read hex3 on stdin, write bytes on stdout.
   hex2 plus +label 32-bit absolute and ~label 8-bit relative references. */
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

static void trim(char **start, char **end) {
  while (*start < *end && is_space(**start)) (*start)++;
  while (*end > *start && is_space((*end)[-1])) (*end)--;
}

static long find_label(char *name, long length) {
  long i;
  for (i = 0; i < label_count; i++) {
    if (label_lengths[i] != length) continue;
    long j;
    int same = 1;
    for (j = 0; j < length; j++)
      if (label_names[i][j] != name[j]) { same = 0; break; }
    if (same) return label_offsets[i];
  }
  return -1;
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
      long length = q - (p + 1);
      if (length <= 0 || length >= MAX_NAME) die("invalid label\n");
      if (label_count >= MAX_LABELS) die("too many labels\n");
      if (find_label(p + 1, length) >= 0) die("duplicate label\n");
      long i;
      for (i = 0; i < length; i++) label_names[label_count][i] = p[1 + i];
      label_lengths[label_count] = length;
      label_offsets[label_count] = offset;
      label_count++;
      continue;
    }
    while (p < q) {
      while (p < q && is_space(*p)) p++;
      if (p == q) break;
      char *token = p;
      while (p < q && !is_space(*p)) p++;
      long length = p - token;
      if (token[0] == '!') {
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
      if (token[0] == '!') {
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
