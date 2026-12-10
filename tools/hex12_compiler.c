/* Freestanding hex12 compiler: compile a tiny imperative language on stdin
   into a hex11 source image on stdout. */
typedef long i64;
typedef unsigned int u32;
typedef unsigned char u8;

#define MAX_INPUT (1u << 20)
#define MAX_CODE (1u << 20)
#define MAX_VARS 4
#define MAX_NAME 32

static char input[MAX_INPUT];
static long input_length;
static u8 code[MAX_CODE];
static long code_length;
static u8 image[MAX_CODE + 256];
static long image_length;
static char output_line[96];

static u8 vars_names[MAX_VARS][MAX_NAME];
static long vars_lengths[MAX_VARS];
static long var_count;

static long position;
static int token;
static long number_value;
static char ident_value[MAX_NAME];
static long ident_length;

enum {
  T_EOF = 0,
  T_NUMBER,
  T_IDENT,
  T_PLUS,
  T_MINUS,
  T_STAR,
  T_LPAREN,
  T_RPAREN,
  T_EQUAL,
  T_SEMI,
  T_LET,
  T_PUTCHAR,
  T_EXIT,
};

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
  input_length = total;
}

static int is_space(char c) {
  return c == ' ' || c == '\t' || c == '\r' || c == '\n';
}

static int is_digit(char c) { return c >= '0' && c <= '9'; }

static int is_alpha(char c) {
  return (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') || c == '_';
}

static int is_alnum(char c) { return is_alpha(c) || is_digit(c); }

static int keyword(char *text, long length, const char *word) {
  long i = 0;
  while (word[i]) i++;
  if (i != length) return 0;
  for (i = 0; i < length; i++)
    if (text[i] != word[i]) return 0;
  return 1;
}

static void next_token(void) {
  while (position < input_length) {
    char c = input[position];
    if (is_space(c)) {
      position++;
      continue;
    }
    if (c == '#') {
      while (position < input_length && input[position] != '\n') position++;
      continue;
    }
    break;
  }
  if (position >= input_length) {
    token = T_EOF;
    return;
  }
  char c = input[position];
  if (is_digit(c)) {
    long value = 0;
    while (position < input_length && is_digit(input[position])) {
      value = value * 10 + (input[position] - '0');
      position++;
    }
    number_value = value;
    token = T_NUMBER;
    return;
  }
  if (is_alpha(c)) {
    long length = 0;
    while (position < input_length && is_alnum(input[position])) {
      if (length >= MAX_NAME - 1) die("identifier too long\n");
      ident_value[length++] = input[position++];
    }
    ident_length = length;
    if (keyword(ident_value, length, "let"))
      token = T_LET;
    else if (keyword(ident_value, length, "putchar"))
      token = T_PUTCHAR;
    else if (keyword(ident_value, length, "exit"))
      token = T_EXIT;
    else
      token = T_IDENT;
    return;
  }
  position++;
  if (c == '+') token = T_PLUS;
  else if (c == '-') token = T_MINUS;
  else if (c == '*') token = T_STAR;
  else if (c == '(') token = T_LPAREN;
  else if (c == ')') token = T_RPAREN;
  else if (c == '=') token = T_EQUAL;
  else if (c == ';') token = T_SEMI;
  else die("unexpected character\n");
}

static void expect(int wanted, const char *message) {
  if (token != wanted) die(message);
  next_token();
}

static long find_var(char *name, long length) {
  long i;
  for (i = 0; i < var_count; i++) {
    if (vars_lengths[i] != length) continue;
    long j;
    int same = 1;
    for (j = 0; j < length; j++)
      if (vars_names[i][j] != name[j]) { same = 0; break; }
    if (same) return i;
  }
  return -1;
}

static long add_var(char *name, long length) {
  if (var_count >= MAX_VARS) die("too many variables\n");
  long i;
  for (i = 0; i < length; i++) vars_names[var_count][i] = name[i];
  vars_lengths[var_count] = length;
  return var_count++;
}

static void emit(u8 byte) {
  if (code_length >= (long)sizeof(code)) die("program too large\n");
  code[code_length++] = byte;
}

static void emit_u32(u32 value) {
  emit((u8)(value & 0xff));
  emit((u8)((value >> 8) & 0xff));
  emit((u8)((value >> 16) & 0xff));
  emit((u8)((value >> 24) & 0xff));
}

static void load_constant(u32 value) {
  emit(0x48);
  emit(0xc7);
  emit(0xc0);
  emit_u32(value);
}

static void load_variable(long index) {
  emit(0x4c);
  emit(0x89);
  emit((u8)(0xe0 | (index << 3)));
}

static void store_variable(long index) {
  emit(0x49);
  emit(0x89);
  emit((u8)(0xc4 | index));
}

static void gen_expr(void);

static void gen_factor(void) {
  if (token == T_NUMBER) {
    load_constant((u32)number_value);
    next_token();
    return;
  }
  if (token == T_IDENT) {
    long index = find_var(ident_value, ident_length);
    if (index < 0) die("undefined variable\n");
    load_variable(index);
    next_token();
    return;
  }
  if (token == T_LPAREN) {
    next_token();
    gen_expr();
    expect(T_RPAREN, "expected )\n");
    return;
  }
  die("expected expression\n");
}

static void gen_term(void) {
  gen_factor();
  while (token == T_STAR) {
    next_token();
    emit(0x50);
    gen_factor();
    emit(0x48);
    emit(0x89);
    emit(0xc1);
    emit(0x58);
    emit(0x48);
    emit(0x0f);
    emit(0xaf);
    emit(0xc1);
  }
}

static void gen_expr(void) {
  gen_term();
  while (token == T_PLUS || token == T_MINUS) {
    int operation = token;
    next_token();
    emit(0x50);
    gen_term();
    emit(0x48);
    emit(0x89);
    emit(0xc1);
    emit(0x58);
    emit(0x48);
    if (operation == T_PLUS) {
      emit(0x01);
      emit(0xc8);
    } else {
      emit(0x29);
      emit(0xc8);
    }
  }
}

static void gen_putchar(void) {
  gen_expr();
  expect(T_SEMI, "expected ;\n");
  emit(0x50);
  emit(0x48);
  emit(0x89);
  emit(0xe6);
  emit(0x48);
  emit(0xc7);
  emit(0xc2);
  emit_u32(1);
  emit(0x48);
  emit(0xc7);
  emit(0xc0);
  emit_u32(1);
  emit(0x48);
  emit(0xc7);
  emit(0xc7);
  emit_u32(1);
  emit(0x0f);
  emit(0x05);
  emit(0x59);
}

static void gen_exit(void) {
  gen_expr();
  expect(T_SEMI, "expected ;\n");
  emit(0x48);
  emit(0x89);
  emit(0xc7);
  emit(0x48);
  emit(0xc7);
  emit(0xc0);
  emit_u32(60);
  emit(0x0f);
  emit(0x05);
}

static void gen_statement(void) {
  if (token == T_LET) {
    next_token();
    if (token != T_IDENT) die("expected variable name\n");
    long index = find_var(ident_value, ident_length);
    if (index < 0) index = add_var(ident_value, ident_length);
    next_token();
    expect(T_EQUAL, "expected =\n");
    gen_expr();
    expect(T_SEMI, "expected ;\n");
    store_variable(index);
    return;
  }
  if (token == T_IDENT) {
    long index = find_var(ident_value, ident_length);
    if (index < 0) die("undefined variable\n");
    next_token();
    expect(T_EQUAL, "expected =\n");
    gen_expr();
    expect(T_SEMI, "expected ;\n");
    store_variable(index);
    return;
  }
  if (token == T_PUTCHAR) {
    next_token();
    gen_putchar();
    return;
  }
  if (token == T_EXIT) {
    next_token();
    gen_exit();
    return;
  }
  die("expected statement\n");
}

static void gen_program(void) {
  next_token();
  while (token != T_EOF) gen_statement();
  emit(0x48);
  emit(0xc7);
  emit(0xc0);
  emit_u32(60);
  emit(0x31);
  emit(0xff);
  emit(0x0f);
  emit(0x05);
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

static void put_u64(u8 *at, u32 low, u32 high) {
  put_u32(at, low);
  put_u32(at + 4, high);
}

static void build_image(void) {
  if (code_length + 120 > (long)sizeof(image)) die("program too large\n");
  u8 *h = image;
  h[0] = 0x7f;
  h[1] = 'E';
  h[2] = 'L';
  h[3] = 'F';
  h[4] = 2;
  h[5] = 1;
  h[6] = 1;
  h[7] = 0;
  long i;
  for (i = 8; i < 16; i++) h[i] = 0;
  put_u16(h + 16, 2);
  put_u16(h + 18, 0x3e);
  put_u32(h + 20, 1);
  put_u64(h + 24, 0x400078, 0);
  put_u64(h + 32, 0x40, 0);
  put_u64(h + 40, 0, 0);
  put_u32(h + 48, 0);
  put_u16(h + 52, 0x40);
  put_u16(h + 54, 0x38);
  put_u16(h + 56, 1);
  put_u16(h + 58, 0);
  put_u16(h + 60, 0);
  put_u16(h + 62, 0);
  put_u32(h + 64, 1);
  put_u32(h + 68, 5);
  put_u64(h + 72, 0, 0);
  put_u64(h + 80, 0x400000, 0);
  put_u64(h + 88, 0x400000, 0);
  u32 size = (u32)(120 + code_length);
  put_u64(h + 96, size, 0);
  put_u64(h + 104, size, 0);
  put_u64(h + 112, 0x1000, 0);
  for (i = 0; i < code_length; i++) image[120 + i] = code[i];
  image_length = 120 + code_length;
}

static void write_hex(void) {
  const char *digits = "0123456789abcdef";
  long offset = 0;
  while (offset < image_length) {
    long count = image_length - offset;
    if (count > 16) count = 16;
    long length = 0;
    long i;
    for (i = 0; i < count; i++) {
      if (i) output_line[length++] = ' ';
      u8 byte = image[offset + i];
      output_line[length++] = digits[byte >> 4];
      output_line[length++] = digits[byte & 0xf];
    }
    output_line[length++] = '\n';
    long written = 0;
    while (written < length) {
      long result = sys3(1, 1, (i64)(output_line + written), length - written);
      if (result <= 0) die("write error\n");
      written += result;
    }
    offset += count;
  }
}

void _start(void) {
  read_all();
  gen_program();
  build_image();
  write_hex();
  sys3(60, 0, 0, 0);
  for (;;) {}
}
