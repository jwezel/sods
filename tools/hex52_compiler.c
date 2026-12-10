/* Freestanding hex34 compiler: hex30 with room for self-hosted structs. */
typedef long i64;
typedef unsigned int u32;
typedef unsigned char u8;

#define MAX_INPUT (1u << 20)
#define MAX_CODE (1u << 20)
#define MAX_VARS 128
#define MAX_FUNCS 256
#define MAX_FIXUPS 4096
#define MAX_NAME 32
#define MAX_DATA (1u << 20)
#define MAX_STRING 1024
#define MAX_DATA_FIXUPS 4096
#define TY_INT 0
#define TY_PTR8 1
#define TY_PTR64 2
#define TY_FNPTR 3
#define TY_STRUCT_BASE 100
#define TY_CHAR 4
#define TY_SHORT 5
#define TY_INT32 6
#define TY_LONG 7
#define TY_PTR_STRUCT_BASE 200
#define TY_ARRAY_BASE 300
#define TY_ARRAY2_BASE 400
#define TY_PTR_SCALAR_BASE 500
#define MAX_STRUCTS 16
#define MAX_FIELDS 16
#define MAX_PARAMS 8
#define HEAP_SIZE (1u << 20)
#define MAX_HEAP_FIXUPS 64
#define MAX_SCOPES 32
#define MAX_CONSTS 64
#define MAX_GLOBALS 512
#define MAX_INCLUDE (1u << 16)
#define MAX_INCLUDE_DEPTH 8

static const char PRELUDE[] =
  "fn strlen(s: ptr8) -> int {\n"
  "  let i = 0;\n"
  "  while (s[i] != 0) { i = i + 1; }\n"
  "  return i;\n"
  "}\n"
  "fn strcmp(a: ptr8, b: ptr8) -> int {\n"
  "  let i = 0;\n"
  "  while (a[i] == b[i]) {\n"
  "    if (a[i] == 0) { return 0; }\n"
  "    i = i + 1;\n"
  "  }\n"
  "  if (a[i] < b[i]) { return 0 - 1; }\n"
  "  return 1;\n"
  "}\n"
  "fn strcpy(dst: ptr8, src: ptr8) -> ptr8 {\n"
  "  let i = 0;\n"
  "  while (src[i] != 0) { dst[i] = src[i]; i = i + 1; }\n"
  "  dst[i] = 0;\n"
  "  return dst;\n"
  "}\n"
  "fn div10(n: int) -> int {\n"
  "  let q = 0;\n"
  "  while (n >= 10) { n = n - 10; q = q + 1; }\n"
  "  return q;\n"
  "}\n"
  "fn mod10(n: int) -> int {\n"
  "  while (n >= 10) { n = n - 10; }\n"
  "  return n;\n"
  "}\n"
  "fn print_int(n: int) -> int {\n"
  "  if (n < 0) { putchar 45; n = 0 - n; }\n"
  "  if (n == 0) { putchar 48; return 0; }\n"
  "  let buf = alloc(24);\n"
  "  let count = 0;\n"
  "  while (n > 0) {\n"
  "    buf[count] = 48 + mod10(n);\n"
  "    n = div10(n);\n"
  "    count = count + 1;\n"
  "  }\n"
  "  while (count > 0) {\n"
  "    count = count - 1;\n"
  "    putchar buf[count];\n"
  "  }\n"
  "  free(buf);\n"
  "  return 0;\n"
  "}\n"
  "fn emit_int(buf: ptr8, at: int, n: int) -> int {\n"
  "  if (n < 0) { buf[at] = 45; at = at + 1; n = 0 - n; }\n"
  "  if (n == 0) { buf[at] = 48; return at + 1; }\n"
  "  let digits = alloc(24);\n"
  "  let count = 0;\n"
  "  while (n > 0) {\n"
  "    digits[count] = 48 + mod10(n);\n"
  "    n = div10(n);\n"
  "    count = count + 1;\n"
  "  }\n"
  "  while (count > 0) {\n"
  "    count = count - 1;\n"
  "    buf[at] = digits[count];\n"
  "    at = at + 1;\n"
  "  }\n"
  "  free(digits);\n"
  "  return at;\n"
  "}\n"
  "fn append_str(buf: ptr8, at: int, s: ptr8) -> int {\n"
  "  let i = 0;\n"
  "  while (s[i] != 0) {\n"
  "    buf[at] = s[i];\n"
  "    at = at + 1;\n"
  "    i = i + 1;\n"
  "  }\n"
  "  return at;\n"
  "}\n"
  "fn format(fmt: ptr8, a: int, b: int, c: int) -> int {\n"
  "  let out = alloc(512);\n"
  "  let i = 0;\n"
  "  let o = 0;\n"
  "  let arg = 0;\n"
  "  while (fmt[i] != 0) {\n"
  "    if (fmt[i] == 37) {\n"
  "      i = i + 1;\n"
  "      let spec = fmt[i];\n"
  "      if (spec == 37) {\n"
  "        out[o] = 37;\n"
  "        o = o + 1;\n"
  "      } else {\n"
  "        let value = 0;\n"
  "        if (arg == 0) { value = a; }\n"
  "        if (arg == 1) { value = b; }\n"
  "        if (arg == 2) { value = c; }\n"
  "        arg = arg + 1;\n"
  "        if (spec == 100) {\n"
  "          o = emit_int(out, o, value);\n"
  "        } else {\n"
  "          if (spec == 115) {\n"
  "            o = append_str(out, o, bytes(value));\n"
  "          } else {\n"
  "            if (spec == 99) {\n"
  "              out[o] = value;\n"
  "              o = o + 1;\n"
  "            } else {\n"
  "              out[o] = spec;\n"
  "              o = o + 1;\n"
  "            }\n"
  "          }\n"
  "        }\n"
  "      }\n"
  "    } else {\n"
  "      out[o] = fmt[i];\n"
  "      o = o + 1;\n"
  "    }\n"
  "    i = i + 1;\n"
  "  }\n"
  "  write(out, o);\n"
  "  free(out);\n"
  "  return o;\n"
  "}\n"
  "fn printf0(fmt: ptr8) -> int { return format(fmt, 0, 0, 0); }\n"
  "fn printf1(fmt: ptr8, a: int) -> int { return format(fmt, a, 0, 0); }\n"
  "fn printf2(fmt: ptr8, a: int, b: int) -> int { return format(fmt, a, b, 0); }\n"
  "fn printf3(fmt: ptr8, a: int, b: int, c: int) -> int {\n"
  "  return format(fmt, a, b, c);\n"
  "}\n";

static char input[MAX_INPUT];
static long input_length;
static u8 code[MAX_CODE];
static long code_length;
static u8 image[MAX_CODE + MAX_DATA + 256];
static long image_length;
static u8 data[MAX_DATA];
static long data_length;
static long data_fixup_positions[MAX_DATA_FIXUPS];
static long data_fixup_offsets[MAX_DATA_FIXUPS];
static long data_fixup_count;
static long heap_pointer_offset;
static long free_head_offset;
static long scope_marks[MAX_SCOPES];
static long scope_count;
static long heap_end_positions[MAX_HEAP_FIXUPS];
static long heap_end_count;
static unsigned long image_filesz;
static unsigned long image_memsz;
static u8 string_value[MAX_STRING];
static long string_length;
static char output_line[96];

static u8 local_names[MAX_VARS][MAX_NAME];
static long local_lengths[MAX_VARS];
static int local_types[MAX_VARS];
static long local_cols[MAX_VARS];
static int current_cols;
static long local_count;
static long max_local_count;
static int in_function;
static long frame_patch;
static long return_jumps[MAX_FIXUPS];
static long return_count;

static char func_names[MAX_FUNCS][MAX_NAME];
static long func_lengths[MAX_FUNCS];
static long func_params[MAX_FUNCS];
static long func_address[MAX_FUNCS];
static int func_defined[MAX_FUNCS];
static int func_return_types[MAX_FUNCS];
static int func_variadic[MAX_FUNCS];
static int func_param_types[MAX_FUNCS][MAX_PARAMS];
static long func_count;
static char struct_names[MAX_STRUCTS][MAX_NAME];
static long struct_lengths[MAX_STRUCTS];
static long struct_field_counts[MAX_STRUCTS];
static char field_names[MAX_STRUCTS][MAX_FIELDS][MAX_NAME];
static long field_lengths[MAX_STRUCTS][MAX_FIELDS];
static int field_types[MAX_STRUCTS][MAX_FIELDS];
static long field_offsets[MAX_STRUCTS][MAX_FIELDS];
static long field_sizes[MAX_STRUCTS][MAX_FIELDS];
static long struct_sizes[MAX_STRUCTS];
static long struct_count;
static int current_return_type;

static long call_positions[MAX_FIXUPS];
static char call_names[MAX_FIXUPS][MAX_NAME];
static long call_lengths[MAX_FIXUPS];
static long call_args[MAX_FIXUPS];
static int call_arg_types[MAX_FIXUPS][MAX_PARAMS];
static int call_forward[MAX_FIXUPS];
static long call_count;
static long address_positions[MAX_FIXUPS];
static char address_names[MAX_FIXUPS][MAX_NAME];
static long address_lengths[MAX_FIXUPS];
static long address_count;
static char const_names[MAX_CONSTS][MAX_NAME];
static long const_lengths[MAX_CONSTS];
static long const_values[MAX_CONSTS];
static long const_count;
static char global_names[MAX_GLOBALS][MAX_NAME];
static long global_lengths[MAX_GLOBALS];
static long global_offsets[MAX_GLOBALS];
static int global_types[MAX_GLOBALS];
static int global_tentative[MAX_GLOBALS];
static long global_cols[MAX_GLOBALS];
static long global_count;
static char declared_names[MAX_FUNCS][MAX_NAME];
static long declared_lengths[MAX_FUNCS];
static long declared_count;
#define MAX_LABELS 128
#define MAX_GOTOS 256
static char label_names[MAX_LABELS][MAX_NAME];
static long label_lengths[MAX_LABELS];
static long label_positions[MAX_LABELS];
static long label_count;
static char goto_names[MAX_GOTOS][MAX_NAME];
static long goto_lengths[MAX_GOTOS];
static long goto_positions[MAX_GOTOS];
static long goto_count;
#define MAX_TYPEDEFS 64
static char typedef_names[MAX_TYPEDEFS][MAX_NAME];
static long typedef_lengths[MAX_TYPEDEFS];
static int typedef_types[MAX_TYPEDEFS];
static long typedef_count;
#define MAX_BREAKS 64
#define MAX_SWITCH_CASES 64
static long break_positions[MAX_BREAKS];
static int break_count;
static long continue_positions[MAX_BREAKS];
static int continue_count;
static int loop_depth;

static long position;
static long token_start;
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
  T_COMMA,
  T_LET,
  T_PUTCHAR,
  T_EXIT,
  T_IF,
  T_ELSE,
  T_WHILE,
  T_LBRACE,
  T_RBRACE,
  T_EQEQ,
  T_NE,
  T_LT,
  T_LE,
  T_GT,
  T_GE,
  T_FN,
  T_RETURN,
  T_STRING,
  T_LBRACKET,
  T_RBRACKET,
  T_PUTS,
  T_WORD,
  T_BYTES,
  T_WORDS,
  T_DOT,
  T_COLON,
  T_ARROW,
  T_STRUCT,
  T_ALLOC,
  T_FREE,
  T_FNPTR,
  T_WRITE,
  T_CONST,
  T_GLOBAL,
  T_READ,
  T_SLASH,
  T_PERCENT,
  T_NOT,
  T_AND,
  T_OR,
  T_SLURP,
  T_FOR,
  T_SWITCH,
  T_CASE,
  T_DEFAULT,
  T_BREAK,
  T_CONTINUE,
  T_DO,
  T_ENUM,
  T_UNION,
  T_AMP,
  T_PIPE,
  T_CARET,
  T_TILDE,
  T_SHL,
  T_SHR,
  T_TYPEDEF,
  T_GOTO,
  T_SIZEOF,
  T_PTR,
  T_STATIC,
  T_EXTERN,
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

static int is_space(char c);

static char expanded[MAX_INPUT];
static long expanded_length;
static char include_buffers[MAX_INCLUDE_DEPTH + 1][MAX_INCLUDE];
static char include_path[512];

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

static int include_line(char *line, long length, char **path, long *path_length) {
  char *q = line;
  char *end = line + length;
  while (q < end && is_space(*q)) q++;
  const char *word = "include";
  long i;
  for (i = 0; i < 7; i++)
    if (q + i >= end || q[i] != word[i]) return 0;
  q += 7;
  if (q >= end || !is_space(*q)) return 0;
  while (q < end && is_space(*q)) q++;
  if (q >= end || *q != '"') return 0;
  q++;
  *path = q;
  while (q < end && *q != '"') q++;
  if (q >= end) return 0;
  *path_length = q - *path;
  return 1;
}

static void expand_source(char *start, long length, int depth) {
  if (depth > MAX_INCLUDE_DEPTH) die("include depth exceeded\n");
  char *p = start;
  char *end = start + length;
  while (p < end) {
    char *line = p;
    while (p < end && *p != '\n') p++;
    long line_length = p - line;
    char *path;
    long path_length;
    if (include_line(line, line_length, &path, &path_length)) {
      long size = 0;
      read_include(path, path_length, depth, &size);
      expand_source(include_buffers[depth], size, depth + 1);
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
  long prelude_length = 0;
  while (PRELUDE[prelude_length]) prelude_length++;
  if (prelude_length + expanded_length >= (long)sizeof(input))
    die("input too large\n");
  long i;
  for (i = 0; i < prelude_length; i++) input[i] = PRELUDE[i];
  for (i = 0; i < expanded_length; i++)
    input[prelude_length + i] = expanded[i];
  input_length = prelude_length + expanded_length;
  input[input_length] = 0;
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
  prepare_input();
}

static int is_space(char c) {
  return c == ' ' || c == '\t' || c == '\r' || c == '\n';
}

static int is_digit(char c) { return c >= '0' && c <= '9'; }

static int is_alpha(char c) {
  return (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') || c == '_';
}

static int is_alnum(char c) { return is_alpha(c) || is_digit(c); }

static int hex_value(char c) {
  if (c >= '0' && c <= '9') return c - '0';
  if (c >= 'a' && c <= 'f') return c - 'a' + 10;
  if (c >= 'A' && c <= 'F') return c - 'A' + 10;
  return -1;
}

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
  token_start = position;
  char c = input[position];
  if (c == '"') {
    position++;
    long length = 0;
    while (position < input_length && input[position] != '"') {
      char value = input[position++];
      if (value == '\\') {
        if (position >= input_length) die("unterminated string\n");
        char escape = input[position++];
        if (escape == 'n') value = '\n';
        else if (escape == 't') value = '\t';
        else if (escape == '0') value = 0;
        else if (escape == '\\') value = '\\';
        else if (escape == '"') value = '"';
        else if (escape == 'x') {
          if (position + 2 > input_length) die("invalid escape\n");
          int high = hex_value(input[position]);
          int low = hex_value(input[position + 1]);
          if (high < 0 || low < 0) die("invalid escape\n");
          value = (char)((high << 4) | low);
          position += 2;
        } else {
          die("invalid escape\n");
        }
      }
      if (length >= MAX_STRING - 1) die("string too long\n");
      string_value[length++] = (u8)value;
    }
    if (position >= input_length) die("unterminated string\n");
    position++;
    string_length = length;
    token = T_STRING;
    return;
  }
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
    else if (keyword(ident_value, length, "if"))
      token = T_IF;
    else if (keyword(ident_value, length, "else"))
      token = T_ELSE;
    else if (keyword(ident_value, length, "while"))
      token = T_WHILE;
    else if (keyword(ident_value, length, "fn"))
      token = T_FN;
    else if (keyword(ident_value, length, "return"))
      token = T_RETURN;
    else if (keyword(ident_value, length, "puts"))
      token = T_PUTS;
    else if (keyword(ident_value, length, "word"))
      token = T_WORD;
    else if (keyword(ident_value, length, "bytes"))
      token = T_BYTES;
    else if (keyword(ident_value, length, "words"))
      token = T_WORDS;
    else if (keyword(ident_value, length, "struct"))
      token = T_STRUCT;
    else if (keyword(ident_value, length, "alloc"))
      token = T_ALLOC;
    else if (keyword(ident_value, length, "free"))
      token = T_FREE;
    else if (keyword(ident_value, length, "fnptr"))
      token = T_FNPTR;
    else if (keyword(ident_value, length, "write"))
      token = T_WRITE;
    else if (keyword(ident_value, length, "const"))
      token = T_CONST;
    else if (keyword(ident_value, length, "global"))
      token = T_GLOBAL;
    else if (keyword(ident_value, length, "read"))
      token = T_READ;
    else if (keyword(ident_value, length, "slurp"))
      token = T_SLURP;
    else if (keyword(ident_value, length, "for"))
      token = T_FOR;
    else if (keyword(ident_value, length, "switch"))
      token = T_SWITCH;
    else if (keyword(ident_value, length, "case"))
      token = T_CASE;
    else if (keyword(ident_value, length, "default"))
      token = T_DEFAULT;
    else if (keyword(ident_value, length, "break"))
      token = T_BREAK;
    else if (keyword(ident_value, length, "continue"))
      token = T_CONTINUE;
    else if (keyword(ident_value, length, "do"))
      token = T_DO;
    else if (keyword(ident_value, length, "enum"))
      token = T_ENUM;
    else if (keyword(ident_value, length, "union"))
      token = T_UNION;
    else if (keyword(ident_value, length, "typedef"))
      token = T_TYPEDEF;
    else if (keyword(ident_value, length, "goto"))
      token = T_GOTO;
    else if (keyword(ident_value, length, "sizeof"))
      token = T_SIZEOF;
    else if (keyword(ident_value, length, "ptr"))
      token = T_PTR;
    else if (keyword(ident_value, length, "static"))
      token = T_STATIC;
    else if (keyword(ident_value, length, "extern"))
      token = T_EXTERN;
    else
      token = T_IDENT;
    return;
  }
  position++;
  if (c == '+') token = T_PLUS;
  else if (c == '-') {
    if (position < input_length && input[position] == '>') {
      position++;
      token = T_ARROW;
    } else {
      token = T_MINUS;
    }
  }
  else if (c == '*') token = T_STAR;
  else if (c == '/') token = T_SLASH;
  else if (c == '%') token = T_PERCENT;
  else if (c == '(') token = T_LPAREN;
  else if (c == ')') token = T_RPAREN;
  else if (c == '{') token = T_LBRACE;
  else if (c == '}') token = T_RBRACE;
  else if (c == ';') token = T_SEMI;
  else if (c == ',') token = T_COMMA;
  else if (c == '.') token = T_DOT;
  else if (c == ':') token = T_COLON;
  else if (c == '[') token = T_LBRACKET;
  else if (c == ']') token = T_RBRACKET;
  else if (c == '=') {
    if (position < input_length && input[position] == '=') {
      position++;
      token = T_EQEQ;
    } else {
      token = T_EQUAL;
    }
  } else if (c == '!') {
    if (position < input_length && input[position] == '=') {
      position++;
      token = T_NE;
    } else {
      token = T_NOT;
    }
  } else if (c == '&') {
    if (position < input_length && input[position] == '&') {
      position++;
      token = T_AND;
    } else {
      token = T_AMP;
    }
  } else if (c == '|') {
    if (position < input_length && input[position] == '|') {
      position++;
      token = T_OR;
    } else {
      token = T_PIPE;
    }
  } else if (c == '^') {
    token = T_CARET;
  } else if (c == '~') {
    token = T_TILDE;
  } else if (c == '<') {
    if (position < input_length && input[position] == '=') {
      position++;
      token = T_LE;
    } else if (position < input_length && input[position] == '<') {
      position++;
      token = T_SHL;
    } else {
      token = T_LT;
    }
  } else if (c == '>') {
    if (position < input_length && input[position] == '=') {
      position++;
      token = T_GE;
    } else if (position < input_length && input[position] == '>') {
      position++;
      token = T_SHR;
    } else {
      token = T_GT;
    }
  } else {
    die("unexpected character\n");
  }
}

static void expect(int wanted, const char *message) {
  if (token != wanted) die(message);
  next_token();
}

static long find_local(char *name, long length) {
  long i;
  for (i = local_count - 1; i >= 0; i--) {
    if (local_lengths[i] != length) continue;
    long j;
    int same = 1;
    for (j = 0; j < length; j++)
      if (local_names[i][j] != name[j]) { same = 0; break; }
    if (same) return i;
  }
  return -1;
}

static long add_local(char *name, long length, int type) {
  if (local_count >= MAX_VARS) die("too many local variables\n");
  long i;
  for (i = 0; i < length; i++) local_names[local_count][i] = name[i];
  local_lengths[local_count] = length;
  local_types[local_count] = type;
  local_count++;
  if (local_count > max_local_count) max_local_count = local_count;
  return local_count - 1;
}

static long find_struct(char *name, long length) {
  long i;
  for (i = 0; i < struct_count; i++) {
    if (struct_lengths[i] != length) continue;
    long j;
    int same = 1;
    for (j = 0; j < length; j++)
      if (struct_names[i][j] != name[j]) { same = 0; break; }
    if (same) return i;
  }
  return -1;
}

static long find_field(long id, char *name, long length) {
  long i;
  for (i = 0; i < struct_field_counts[id]; i++) {
    if (field_lengths[id][i] != length) continue;
    long j;
    int same = 1;
    for (j = 0; j < length; j++)
      if (field_names[id][i][j] != name[j]) { same = 0; break; }
    if (same) return i;
  }
  return -1;
}

static long storage_size(int type);

static long element_size(int type) {
  if (type == TY_PTR8) return 1;
  if (type == TY_PTR64) return 8;
  if (type == TY_FNPTR) return 8;
  if (type >= TY_PTR_SCALAR_BASE) return storage_size(type - TY_PTR_SCALAR_BASE);
  if (type >= TY_PTR_STRUCT_BASE) return 8;
  if (type >= TY_STRUCT_BASE) {
    long id = type - TY_STRUCT_BASE;
    return struct_sizes[id];
  }
  return 8;
}

static long struct_id_of(int type) {
  if (type >= TY_PTR_STRUCT_BASE) return type - TY_PTR_STRUCT_BASE;
  if (type >= TY_STRUCT_BASE) return type - TY_STRUCT_BASE;
  return -1;
}

static int is_integer(int type) {
  return type == TY_INT || type == TY_CHAR || type == TY_SHORT ||
         type == TY_INT32 || type == TY_LONG;
}

static int types_compatible(int a, int b) {
  if (a == b) return 1;
  if (is_integer(a) && is_integer(b)) return 1;
  if (struct_id_of(a) >= 0 && struct_id_of(a) == struct_id_of(b)) return 1;
  if (a >= TY_PTR_SCALAR_BASE && b >= TY_ARRAY_BASE &&
      b < TY_ARRAY2_BASE && (a - TY_PTR_SCALAR_BASE) == (b - TY_ARRAY_BASE))
    return 1;
  return 0;
}

static long storage_size(int type) {
  if (type == TY_CHAR) return 1;
  if (type == TY_SHORT) return 2;
  if (type == TY_INT32) return 4;
  if (type == TY_LONG) return 8;
  if (type >= TY_PTR_SCALAR_BASE) return 8;
  if (type >= TY_PTR_STRUCT_BASE) return 8;
  if (type >= TY_STRUCT_BASE) return struct_sizes[type - TY_STRUCT_BASE];
  return 8;
}

static long find_typedef(char *name, long length) {
  long i;
  for (i = 0; i < typedef_count; i++) {
    if (typedef_lengths[i] != length) continue;
    long j;
    int same = 1;
    for (j = 0; j < length; j++)
      if (typedef_names[i][j] != name[j]) { same = 0; break; }
    if (same) return typedef_types[i];
  }
  return -1;
}

static long find_global(char *name, long length) {
  long i;
  for (i = 0; i < global_count; i++) {
    if (global_lengths[i] != length) continue;
    long j;
    int same = 1;
    for (j = 0; j < length; j++)
      if (global_names[i][j] != name[j]) { same = 0; break; }
    if (same) return i;
  }
  return -1;
}

static long find_constant(char *name, long length) {
  long i;
  for (i = 0; i < const_count; i++) {
    if (const_lengths[i] != length) continue;
    long j;
    int same = 1;
    for (j = 0; j < length; j++)
      if (const_names[i][j] != name[j]) { same = 0; break; }
    if (same) return i;
  }
  return -1;
}

static long find_function(char *name, long length) {
  long i;
  for (i = 0; i < func_count; i++) {
    if (func_lengths[i] != length) continue;
    long j;
    int same = 1;
    for (j = 0; j < length; j++)
      if (func_names[i][j] != name[j]) { same = 0; break; }
    if (same) return i;
  }
  return -1;
}

static long register_function(char *name, long length, long params,
                              int return_type, int variadic) {
  if (func_count >= MAX_FUNCS) die("too many functions\n");
  long i;
  for (i = 0; i < length; i++) func_names[func_count][i] = name[i];
  func_lengths[func_count] = length;
  func_params[func_count] = params;
  func_return_types[func_count] = return_type;
  func_variadic[func_count] = variadic;
  func_address[func_count] = code_length;
  func_defined[func_count] = 1;
  return func_count++;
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

static void emit_data(u8 *bytes, long length) {
  if (data_length + length > (long)sizeof(data)) die("data too large\n");
  long i;
  for (i = 0; i < length; i++) data[data_length + i] = bytes[i];
  data_length += length;
}

static void emit_data_byte(u8 byte);

static void emit_data_u64(unsigned long value) {
  long i;
  for (i = 0; i < 8; i++) emit_data_byte((u8)((value >> (8 * i)) & 0xff));
}

static void emit_data_byte(u8 byte) {
  if (data_length >= (long)sizeof(data)) die("data too large\n");
  data[data_length++] = byte;
}

static long reserve_data(long size) {
  if (data_length + size > (long)sizeof(data)) die("data too large\n");
  long start = data_length;
  long i;
  for (i = 0; i < size; i++) data[data_length + i] = 0;
  data_length += size;
  return start;
}

static void write_u64_at(u8 *dest, long offset, unsigned long value) {
  long i;
  for (i = 0; i < 8; i++)
    dest[offset + i] = (u8)((value >> (8 * i)) & 0xff);
}

static void record_data_fixup(long offset) {
  if (data_fixup_count >= MAX_DATA_FIXUPS)
    die("too many data references\n");
  data_fixup_positions[data_fixup_count] = code_length;
  data_fixup_offsets[data_fixup_count] = offset;
  data_fixup_count++;
}

static void emit_absolute_load_slot(long offset) {
  emit(0x48);
  emit(0x8b);
  emit(0x14);
  emit(0x25);
  record_data_fixup(offset);
  emit_u32(0);
}

static void emit_absolute_store_slot(long offset) {
  emit(0x48);
  emit(0x89);
  emit(0x04);
  emit(0x25);
  record_data_fixup(offset);
  emit_u32(0);
}

static void emit_absolute_store_r8_slot(long offset) {
  emit(0x4c);
  emit(0x89);
  emit(0x04);
  emit(0x25);
  record_data_fixup(offset);
  emit_u32(0);
}

static void emit_load_global(long offset) {
  emit(0x48);
  emit(0x8b);
  emit(0x04);
  emit(0x25);
  record_data_fixup(offset);
  emit_u32(0);
}

static void emit_store_global(long offset) {
  emit(0x48);
  emit(0x89);
  emit(0x04);
  emit(0x25);
  record_data_fixup(offset);
  emit_u32(0);
}

static void emit_data_address(long offset) {
  emit(0xb8);
  record_data_fixup(offset);
  emit_u32(0);
}

static void emit_load_global_typed(long offset, int type) {
  emit(0x48);
  if (type == TY_CHAR) {
    emit(0x0f);
    emit(0xb6);
    emit(0x04);
    emit(0x25);
  } else if (type == TY_SHORT) {
    emit(0x0f);
    emit(0xb7);
    emit(0x04);
    emit(0x25);
  } else if (type == TY_INT32) {
    emit(0x63);
    emit(0x04);
    emit(0x25);
  } else {
    emit(0x8b);
    emit(0x04);
    emit(0x25);
  }
  record_data_fixup(offset);
  emit_u32(0);
}

static void emit_store_global_typed(long offset, int type) {
  if (type == TY_CHAR) {
    emit(0x88);
    emit(0x04);
    emit(0x25);
  } else if (type == TY_SHORT) {
    emit(0x66);
    emit(0x89);
    emit(0x04);
    emit(0x25);
  } else if (type == TY_INT32) {
    emit(0x89);
    emit(0x04);
    emit(0x25);
  } else {
    emit(0x48);
    emit(0x89);
    emit(0x04);
    emit(0x25);
  }
  record_data_fixup(offset);
  emit_u32(0);
}

static void emit_absolute_address_r9(long offset) {
  emit(0x49);
  emit(0xc7);
  emit(0xc1);
  record_data_fixup(offset);
  emit_u32(0);
}

static void setup_heap(void) {
  image_filesz = (unsigned long)(120 + code_length + data_length);
  unsigned long heap_start = (0x400000UL + image_filesz + 0xfffUL) & ~0xfffUL;
  unsigned long heap_end = heap_start + HEAP_SIZE;
  image_memsz = heap_end - 0x400000UL;
  write_u64_at(data, heap_pointer_offset, heap_start);
  long i;
  for (i = 0; i < heap_end_count; i++) {
    long at = heap_end_positions[i];
    code[at] = (u8)(heap_end & 0xff);
    code[at + 1] = (u8)((heap_end >> 8) & 0xff);
    code[at + 2] = (u8)((heap_end >> 16) & 0xff);
    code[at + 3] = (u8)((heap_end >> 24) & 0xff);
  }
}

static void emit_data_pointer(long offset) {
  emit(0x48);
  emit(0xc7);
  emit(0xc0);
  if (data_fixup_count >= MAX_DATA_FIXUPS) die("too many data references\n");
  data_fixup_positions[data_fixup_count] = code_length;
  data_fixup_offsets[data_fixup_count] = offset;
  data_fixup_count++;
  emit_u32(0);
}

static void load_constant(u32 value) {
  emit(0x48);
  emit(0xc7);
  emit(0xc0);
  emit_u32(value);
}

static void load_at_rbp(long displacement) {
  emit(0x48);
  emit(0x8b);
  emit(0x85);
  emit_u32((u32)displacement);
}

static void store_at_rbp(long displacement) {
  emit(0x48);
  emit(0x89);
  emit(0x85);
  emit_u32((u32)displacement);
}

static long local_displacement(long slot) { return -8 * (slot + 1); }

static long parameter_displacement(long index, long count) {
  return 16 + 8 * (count - 1 - index);
}

static void load_local(long slot) { load_at_rbp(local_displacement(slot)); }

static void store_local(long slot) { store_at_rbp(local_displacement(slot)); }

static void add_rsp(long bytes) {
  emit(0x48);
  emit(0x81);
  emit(0xc4);
  emit_u32((u32)bytes);
}

static long emit_jcc(int opcode) {
  emit(0x0f);
  emit((u8)opcode);
  long position = code_length;
  emit_u32(0);
  return position;
}

static long emit_jmp(void) {
  emit(0xe9);
  long position = code_length;
  emit_u32(0);
  return position;
}

static void patch_jump_to(long position, long target) {
  u32 displacement = (u32)(target - (position + 4));
  code[position] = (u8)(displacement & 0xff);
  code[position + 1] = (u8)((displacement >> 8) & 0xff);
  code[position + 2] = (u8)((displacement >> 16) & 0xff);
  code[position + 3] = (u8)((displacement >> 24) & 0xff);
}

static void patch_jump(long position) { patch_jump_to(position, code_length); }

static void emit_prologue(void) {
  emit(0x55);
  emit(0x48);
  emit(0x89);
  emit(0xe5);
  emit(0x48);
  emit(0x81);
  emit(0xec);
  frame_patch = code_length;
  emit_u32(0);
}

static void patch_frame(void) {
  long frame = 8 * max_local_count;
  frame = (frame + 15) & ~15L;
  code[frame_patch] = (u8)(frame & 0xff);
  code[frame_patch + 1] = (u8)((frame >> 8) & 0xff);
  code[frame_patch + 2] = (u8)((frame >> 16) & 0xff);
  code[frame_patch + 3] = (u8)((frame >> 24) & 0xff);
}

static void emit_test(void) {
  emit(0x48);
  emit(0x85);
  emit(0xc0);
}

static int gen_expr(void);
static int gen_unary(void);
static int declared_function(char *name, long length);
static void gen_statement(void);
static void gen_block(void);
static int parse_type(void);
static long parse_const_expr(void);
static void parse_array_initializer(int elem, long base_offset,
                                    long rows, long cols, int dims);
static long parse_const_expr(void);
static void gen_for(void);
static void gen_switch(void);

static void emit_call_fixup(char *name, long length, long argc) {
  if (call_count >= MAX_FIXUPS) die("too many calls\n");
  emit(0xe8);
  call_positions[call_count] = code_length;
  emit_u32(0);
  long i;
  for (i = 0; i < length; i++) call_names[call_count][i] = name[i];
  call_lengths[call_count] = length;
  call_args[call_count] = argc;
  call_count++;
}

static void emit_function_address(char *name, long length) {
  emit(0x48);
  emit(0xc7);
  emit(0xc0);
  if (address_count >= MAX_FIXUPS) die("too many function references\n");
  address_positions[address_count] = code_length;
  long i;
  for (i = 0; i < length; i++) address_names[address_count][i] = name[i];
  address_lengths[address_count] = length;
  address_count++;
  emit_u32(0);
}

static int gen_call(char *name, long length) {
  next_token();
  long argc = 0;
  int arg_types[MAX_PARAMS];
  if (token != T_RPAREN) {
    while (1) {
      if (argc >= MAX_PARAMS) die("too many arguments\n");
      arg_types[argc] = gen_expr();
      emit(0x50);
      argc++;
      if (token == T_COMMA) {
        next_token();
        continue;
      }
      break;
    }
  }
  expect(T_RPAREN, "expected )\n");
  long index = find_function(name, length);
  int variadic = index >= 0 && func_variadic[index];
  long hidden = 0;
  if (index >= 0) {
    if (variadic) {
      if (argc < func_params[index]) die("wrong number of arguments\n");
      hidden = argc - func_params[index];
    } else if (func_params[index] != argc) {
      die("wrong number of arguments\n");
    }
    long i;
    long checked = variadic ? func_params[index] : argc;
    for (i = 0; i < checked; i++) {
      if (!types_compatible(func_param_types[index][i], arg_types[i]))
        die("argument type mismatch\n");
    }
  }
  if (variadic) {
    emit(0x68);
    emit_u32((u32)hidden);
  }
  emit_call_fixup(name, length, argc);
  long fixup = call_count - 1;
  long i;
  for (i = 0; i < argc; i++) call_arg_types[fixup][i] = arg_types[i];
  call_forward[fixup] = index < 0;
  add_rsp(8 * (argc + (variadic ? 1 : 0)));
  if (index >= 0) return func_return_types[index];
  return TY_INT;
}

static void parse_struct_literal(long id, u8 *dest) {
  expect(T_LBRACE, "expected {\n");
  while (token != T_RBRACE) {
    if (token != T_IDENT) die("expected field name\n");
    long field = find_field(id, ident_value, ident_length);
    if (field < 0) die("unknown field\n");
    next_token();
    expect(T_COLON, "expected :\n");
    int type = field_types[id][field];
    if (type >= TY_STRUCT_BASE && type < TY_PTR_STRUCT_BASE) {
      long nested = type - TY_STRUCT_BASE;
      if (token != T_IDENT) die("expected nested struct\n");
      if (find_struct(ident_value, ident_length) != nested)
        die("nested struct type mismatch\n");
      next_token();
      parse_struct_literal(nested, dest + field_offsets[id][field]);
    } else {
      if (token != T_NUMBER) die("field values must be numbers\n");
      write_u64_at(dest, field_offsets[id][field],
                   (unsigned long)number_value);
      next_token();
    }
    if (token == T_COMMA) {
      next_token();
      continue;
    }
    break;
  }
  expect(T_RBRACE, "expected }\n");
}

static int gen_indirect_call(long slot) {
  if (local_types[slot] != TY_FNPTR)
    die("called value is not a function pointer\n");
  next_token();
  long argc = 0;
  if (token != T_RPAREN) {
    while (1) {
      gen_expr();
      emit(0x50);
      argc++;
      if (token == T_COMMA) {
        next_token();
        continue;
      }
      break;
    }
  }
  expect(T_RPAREN, "expected )\n");
  load_local(slot);
  emit(0x49);
  emit(0x89);
  emit(0xc3);
  emit(0x41);
  emit(0xff);
  emit(0xd3);
  add_rsp(8 * argc);
  return TY_INT;
}

static int gen_slurp(void) {
  next_token();
  expect(T_LPAREN, "expected (\n");
  if (gen_expr() != TY_PTR8) die("slurp needs a path\n");
  emit(0x50);
  expect(T_COMMA, "expected ,\n");
  if (gen_expr() != TY_PTR8) die("slurp needs a buffer\n");
  emit(0x50);
  expect(T_COMMA, "expected ,\n");
  if (!is_integer(gen_expr())) die("slurp needs a size\n");
  emit(0x50);
  expect(T_RPAREN, "expected )\n");
  emit(0x41); emit(0x5c);
  emit(0x41); emit(0x5d);
  emit(0x41); emit(0x5e);
  emit(0xb8); emit_u32(2);
  emit(0x4c); emit(0x89); emit(0xf7);
  emit(0x31); emit(0xf6);
  emit(0x31); emit(0xd2);
  emit(0x0f); emit(0x05);
  emit(0x48); emit(0x83); emit(0xf8); emit(0x00);
  long fail = emit_jcc(0x8c);
  emit(0x49); emit(0x89); emit(0xc7);
  emit(0x31); emit(0xc0);
  emit(0x4c); emit(0x89); emit(0xff);
  emit(0x4c); emit(0x89); emit(0xee);
  emit(0x4c); emit(0x89); emit(0xe2);
  emit(0x0f); emit(0x05);
  emit(0x49); emit(0x89); emit(0xc5);
  emit(0xb8); emit_u32(3);
  emit(0x4c); emit(0x89); emit(0xff);
  emit(0x0f); emit(0x05);
  emit(0x4c); emit(0x89); emit(0xe8);
  long done = emit_jmp();
  patch_jump_to(fail, code_length);
  emit(0x48); emit(0xc7); emit(0xc0);
  emit_u32(0xffffffff);
  patch_jump_to(done, code_length);
  return TY_INT;
}

static int gen_primary(void) {
  if (token == T_SIZEOF) {
    next_token();
    expect(T_LPAREN, "expected (\n");
    int type = parse_type();
    expect(T_RPAREN, "expected )\n");
    load_constant((u32)storage_size(type));
    return TY_INT;
  }
  if (token == T_NUMBER) {
    load_constant((u32)number_value);
    next_token();
    return TY_INT;
  }
  if (token == T_STRING) {
    long offset = data_length;
    emit_data(string_value, string_length);
    emit_data_byte(0);
    emit_data_pointer(offset);
    next_token();
    return TY_PTR8;
  }
  if (token == T_WORD) {
    next_token();
    expect(T_LBRACKET, "expected [\n");
    long offset = data_length;
    if (token != T_RBRACKET) {
      while (1) {
        if (token != T_NUMBER) die("word elements must be numbers\n");
        emit_data_u64((unsigned long)number_value);
        next_token();
        if (token == T_COMMA) {
          next_token();
          continue;
        }
        break;
      }
    }
    expect(T_RBRACKET, "expected ]\n");
    emit_data_pointer(offset);
    return TY_PTR64;
  }
  if (token == T_LBRACKET) {
    next_token();
    long start = data_length;
    if (token == T_IDENT && find_struct(ident_value, ident_length) >= 0) {
      long id = -1;
      while (token != T_RBRACKET) {
        if (token != T_IDENT) die("expected struct element\n");
        long element = find_struct(ident_value, ident_length);
        if (element < 0) die("unknown struct\n");
        if (id < 0) id = element;
        else if (id != element) die("mixed struct array\n");
        next_token();
        long offset = reserve_data(struct_sizes[id]);
        parse_struct_literal(id, data + offset);
        if (token == T_COMMA) {
          next_token();
          continue;
        }
        break;
      }
      if (id < 0) die("empty struct array\n");
      expect(T_RBRACKET, "expected ]\n");
      emit_data_pointer(start);
      return (int)(TY_PTR_STRUCT_BASE + id);
    }
    while (token != T_RBRACKET) {
      if (token != T_NUMBER || number_value < 0 || number_value > 255)
        die("array elements must be bytes\n");
      emit_data_byte((u8)number_value);
      next_token();
      if (token == T_COMMA) {
        next_token();
        continue;
      }
      break;
    }
    expect(T_RBRACKET, "expected ]\n");
    emit_data_pointer(start);
    return TY_PTR8;
  }
  if (token == T_READ) {
    next_token();
    expect(T_LPAREN, "expected (\n");
    if (gen_expr() != TY_PTR8) die("read needs byte data\n");
    emit(0x50);
    expect(T_COMMA, "expected ,\n");
    if (!is_integer(gen_expr())) die("read needs an integer length\n");
    emit(0x48);
    emit(0x89);
    emit(0xc2);
    emit(0x5e);
    emit(0x31);
    emit(0xff);
    emit(0x31);
    emit(0xc0);
    emit(0x0f);
    emit(0x05);
    expect(T_RPAREN, "expected )\n");
    return TY_INT;
  }
  if (token == T_ALLOC) {
    next_token();
    expect(T_LPAREN, "expected (\n");
    if (!is_integer(gen_expr())) die("alloc needs an integer size\n");
    expect(T_RPAREN, "expected )\n");
    emit(0x48);
    emit(0x83);
    emit(0xc0);
    emit(0x07);
    emit(0x48);
    emit(0x83);
    emit(0xe0);
    emit(0xf8);
    emit(0x48);
    emit(0x83);
    emit(0xc0);
    emit(0x10);
    emit(0x48);
    emit(0x89);
    emit(0xc1);
    emit_absolute_address_r9(free_head_offset);
    long loop = code_length;
    emit(0x49);
    emit(0x8b);
    emit(0x11);
    emit(0x48);
    emit(0x85);
    emit(0xd2);
    long bump = emit_jcc(0x84);
    emit(0x4c);
    emit(0x8b);
    emit(0x42);
    emit(0x08);
    emit(0x49);
    emit(0x39);
    emit(0xc8);
    long reuse = emit_jcc(0x83);
    emit(0x49);
    emit(0x89);
    emit(0xd1);
    emit(0xe9);
    long back = loop - (code_length + 4);
    emit_u32((u32)back);
    patch_jump_to(reuse, code_length);
    emit(0x4c);
    emit(0x8b);
    emit(0x12);
    emit(0x4d);
    emit(0x89);
    emit(0xc3);
    emit(0x49);
    emit(0x29);
    emit(0xcb);
    emit(0x48);
    emit(0x89);
    emit(0x4a);
    emit(0x08);
    emit(0x49);
    emit(0x83);
    emit(0xfb);
    emit(0x20);
    long nosplit = emit_jcc(0x82);
    emit(0x4c);
    emit(0x8d);
    emit(0x04);
    emit(0x0a);
    emit(0x4d);
    emit(0x89);
    emit(0x58);
    emit(0x08);
    emit(0x4d);
    emit(0x89);
    emit(0x10);
    emit(0x4d);
    emit(0x89);
    emit(0x01);
    long done = emit_jmp();
    patch_jump_to(nosplit, code_length);
    emit(0x4d);
    emit(0x89);
    emit(0x11);
    patch_jump_to(done, code_length);
    emit(0x48);
    emit(0x8d);
    emit(0x42);
    emit(0x10);
    long finish = emit_jmp();
    patch_jump_to(bump, code_length);
    emit_absolute_load_slot(heap_pointer_offset);
    emit(0x4c);
    emit(0x8d);
    emit(0x04);
    emit(0x0a);
    emit(0x49);
    emit(0x81);
    emit(0xf8);
    if (heap_end_count >= MAX_HEAP_FIXUPS) die("too many allocations\n");
    heap_end_positions[heap_end_count++] = code_length;
    emit_u32(0);
    long ok = emit_jcc(0x86);
    emit(0xb8);
    emit_u32(60);
    emit(0xbf);
    emit_u32(1);
    emit(0x0f);
    emit(0x05);
    patch_jump(ok);
    emit_absolute_store_r8_slot(heap_pointer_offset);
    emit(0x48);
    emit(0x89);
    emit(0x4a);
    emit(0x08);
    emit(0x48);
    emit(0xc7);
    emit(0x02);
    emit_u32(0);
    emit(0x48);
    emit(0x8d);
    emit(0x42);
    emit(0x10);
    patch_jump_to(finish, code_length);
    return TY_PTR8;
  }
  if (token == T_BYTES || token == T_WORDS) {
    int type = token == T_WORDS ? TY_PTR64 : TY_PTR8;
    next_token();
    expect(T_LPAREN, "expected (\n");
    gen_expr();
    expect(T_RPAREN, "expected )\n");
    return type;
  }
  if (token == T_FNPTR) {
    next_token();
    expect(T_LPAREN, "expected (\n");
    gen_expr();
    expect(T_RPAREN, "expected )\n");
    return TY_FNPTR;
  }
  if (token == T_SLURP) {
    return gen_slurp();
  }
  if (token == T_IDENT &&
      (keyword(ident_value, ident_length, "va_arg") ||
       keyword(ident_value, ident_length, "va_count"))) {
    int is_arg = keyword(ident_value, ident_length, "va_arg");
    next_token();
    expect(T_LPAREN, "expected (\n");
    if (is_arg) {
      if (!is_integer(gen_expr())) die("va_arg index must be an integer\n");
    }
    expect(T_RPAREN, "expected )\n");
    if (is_arg) {
      emit(0x48); emit(0x8b); emit(0x4d); emit(0x10);
      emit(0x48); emit(0x29); emit(0xc1);
      emit(0x48); emit(0x8b); emit(0x44); emit(0xcd); emit(0x10);
    } else {
      emit(0x48); emit(0x8b); emit(0x45); emit(0x10);
    }
    return TY_INT;
  }
  if (token == T_IDENT) {
    char name[MAX_NAME];
    long length = ident_length;
    long i;
    for (i = 0; i < length; i++) name[i] = ident_value[i];
    next_token();
    if (token == T_LPAREN) {
      long slot = find_local(name, length);
      if (slot >= 0) return gen_indirect_call(slot);
      return gen_call(name, length);
    }
    if (token == T_LBRACE) {
      long id = find_struct(name, length);
      if (id < 0) {
        long alias = find_typedef(name, length);
        if (alias >= TY_STRUCT_BASE) id = alias - TY_STRUCT_BASE;
      }
      if (id < 0) die("unknown struct\n");
      long offset = reserve_data(struct_sizes[id]);
      parse_struct_literal(id, data + offset);
      emit_data_pointer(offset);
      return (int)(TY_STRUCT_BASE + id);
    }
    long index = find_local(name, length);
    if (index >= 0) {
      load_local(index);
      current_cols = local_cols[index];
      return local_types[index];
    }
    long global = find_global(name, length);
    if (global >= 0) {
      if (global_types[global] >= TY_ARRAY_BASE) {
        emit_data_address(global_offsets[global]);
        current_cols = global_cols[global];
      } else {
        emit_load_global_typed(global_offsets[global], global_types[global]);
        current_cols = 0;
      }
      return global_types[global];
    }
    long constant = find_constant(name, length);
    if (constant >= 0) {
      load_constant((u32)const_values[constant]);
      return TY_INT;
    }
    if (find_function(name, length) >= 0 ||
        declared_function(name, length)) {
      emit_function_address(name, length);
      return TY_FNPTR;
    }
    die("undefined variable\n");
    return TY_INT;
  }
  if (token == T_LPAREN) {
    next_token();
    if (token == T_IDENT &&
        (keyword(ident_value, ident_length, "char") ||
         keyword(ident_value, ident_length, "short") ||
         keyword(ident_value, ident_length, "int") ||
         keyword(ident_value, ident_length, "long"))) {
      int target = parse_type();
      expect(T_RPAREN, "expected )\n");
      gen_unary();
      if (target == TY_CHAR) {
        emit(0x0f);
        emit(0xb6);
        emit(0xc0);
      } else if (target == TY_SHORT) {
        emit(0x0f);
        emit(0xb7);
        emit(0xc0);
      } else if (target == TY_INT32) {
        emit(0x48);
        emit(0x63);
        emit(0xc0);
      }
      return target;
    }
    int type = gen_expr();
    expect(T_RPAREN, "expected )\n");
    return type;
  }
  die("expected expression\n");
  return TY_INT;
}

static void emit_load_field(int type, long offset) {
  if (type >= TY_STRUCT_BASE && type < TY_PTR_STRUCT_BASE) {
    emit(0x48);
    emit(0x05);
    emit_u32((u32)offset);
    return;
  }
  if (type == TY_CHAR) {
    emit(0x48);
    emit(0x0f);
    emit(0xb6);
    emit(0x80);
  } else if (type == TY_SHORT) {
    emit(0x48);
    emit(0x0f);
    emit(0xb7);
    emit(0x80);
  } else if (type == TY_INT32) {
    emit(0x48);
    emit(0x63);
    emit(0x80);
  } else {
    emit(0x48);
    emit(0x8b);
    emit(0x80);
  }
  emit_u32((u32)offset);
}

static void emit_store_field(int type, long offset) {
  if (type == TY_CHAR) {
    emit(0x88);
    emit(0x90);
  } else if (type == TY_SHORT) {
    emit(0x66);
    emit(0x89);
    emit(0x90);
  } else if (type == TY_INT32) {
    emit(0x89);
    emit(0x90);
  } else {
    emit(0x48);
    emit(0x89);
    emit(0x90);
  }
  emit_u32((u32)offset);
}

static int gen_factor(void) {
  int type = gen_primary();
  while (1) {
    if (token == T_LBRACKET) {
      if (is_integer(type)) die("cannot index an integer\n");
      if (type == TY_FNPTR) die("cannot index a function pointer\n");
      next_token();
      emit(0x50);
      int index_type = gen_expr();
      if (!is_integer(index_type)) die("index must be an integer\n");
      emit(0x48);
      emit(0x89);
      emit(0xc1);
      emit(0x58);
      if (type >= TY_PTR_SCALAR_BASE) {
        int elem = type - TY_PTR_SCALAR_BASE;
        long size = storage_size(elem);
        if (size != 1) { emit(0x48); emit(0x69); emit(0xc9); emit_u32((u32)size); }
        emit(0x48); emit(0x01); emit(0xc8);
        if (elem == TY_CHAR) { emit(0x48); emit(0x0f); emit(0xb6); emit(0x00); }
        else if (elem == TY_SHORT) { emit(0x48); emit(0x0f); emit(0xb7); emit(0x00); }
        else if (elem == TY_INT32) { emit(0x48); emit(0x63); emit(0x00); }
        else { emit(0x48); emit(0x8b); emit(0x00); }
        type = elem;
      } else if (type >= TY_ARRAY2_BASE) {
        int elem = type - TY_ARRAY2_BASE;
        long size = current_cols * storage_size(elem);
        if (size != 1) {
          emit(0x48);
          emit(0x69);
          emit(0xc9);
          emit_u32((u32)size);
        }
        emit(0x48);
        emit(0x01);
        emit(0xc8);
        type = TY_ARRAY_BASE + elem;
        current_cols = 0;
      } else if (type >= TY_ARRAY_BASE) {
        int elem = type - TY_ARRAY_BASE;
        long size = storage_size(elem);
        if (size != 1) {
          emit(0x48);
          emit(0x69);
          emit(0xc9);
          emit_u32((u32)size);
        }
        emit(0x48);
        emit(0x01);
        emit(0xc8);
        type = elem;
        if (elem == TY_CHAR) {
          emit(0x48);
          emit(0x0f);
          emit(0xb6);
          emit(0x00);
        } else if (elem == TY_SHORT) {
          emit(0x48);
          emit(0x0f);
          emit(0xb7);
          emit(0x00);
        } else if (elem == TY_INT32) {
          emit(0x48);
          emit(0x63);
          emit(0x00);
        } else if (elem < TY_STRUCT_BASE) {
          emit(0x48);
          emit(0x8b);
          emit(0x00);
        }
      } else if (type >= TY_PTR_STRUCT_BASE) {
        long id = type - TY_PTR_STRUCT_BASE;
        long size = struct_sizes[id];
        if (size != 1) {
          emit(0x48);
          emit(0x69);
          emit(0xc9);
          emit_u32((u32)size);
        }
        emit(0x48);
        emit(0x01);
        emit(0xc8);
        type = (int)(TY_STRUCT_BASE + id);
      } else if (type >= TY_STRUCT_BASE) {
        long size = struct_sizes[type - TY_STRUCT_BASE];
        if (size != 1) {
          emit(0x48);
          emit(0x69);
          emit(0xc9);
          emit_u32((u32)size);
        }
        emit(0x48);
        emit(0x01);
        emit(0xc8);
      } else {
        int width = type == TY_PTR64 ? 8 : 1;
        if (width == 8) {
          emit(0x48);
          emit(0x8b);
          emit(0x04);
          emit(0xc8);
        } else {
          emit(0x48);
          emit(0x0f);
          emit(0xb6);
          emit(0x04);
          emit(0x08);
        }
        type = TY_INT;
      }
      expect(T_RBRACKET, "expected ]\n");
      continue;
    }
    if (token == T_DOT) {
      if (type < TY_STRUCT_BASE || type >= TY_PTR_STRUCT_BASE)
        die("field access on non-struct\n");
      long id = type - TY_STRUCT_BASE;
      next_token();
      if (token != T_IDENT) die("expected field name\n");
      long field = find_field(id, ident_value, ident_length);
      if (field < 0) die("unknown field\n");
      int field_type = field_types[id][field];
      long offset = field_offsets[id][field];
      emit_load_field(field_type, offset);
      type = field_type;
      next_token();
      continue;
    }
    if (token == T_ARROW) {
      if (type < TY_STRUCT_BASE) die("-> needs a struct pointer\n");
      long id = type >= TY_PTR_STRUCT_BASE
                  ? type - TY_PTR_STRUCT_BASE
                  : type - TY_STRUCT_BASE;
      next_token();
      if (token != T_IDENT) die("expected field name\n");
      long field = find_field(id, ident_value, ident_length);
      if (field < 0) die("unknown field\n");
      int field_type = field_types[id][field];
      long offset = field_offsets[id][field];
      emit_load_field(field_type, offset);
      type = field_type;
      next_token();
      continue;
    }
    break;
  }
  return type;
}

static int gen_unary(void) {
  if (token == T_STAR) {
    next_token();
    int target = gen_unary();
    if (target < TY_PTR_SCALAR_BASE) die("* needs a scalar pointer\n");
    int pointee = target - TY_PTR_SCALAR_BASE;
    if (pointee == TY_CHAR) { emit(0x48); emit(0x0f); emit(0xb6); emit(0x00); }
    else if (pointee == TY_SHORT) { emit(0x48); emit(0x0f); emit(0xb7); emit(0x00); }
    else if (pointee == TY_INT32) { emit(0x48); emit(0x63); emit(0x00); }
    else { emit(0x48); emit(0x8b); emit(0x00); }
    return pointee;
  }
  if (token == T_AMP) {
    next_token();
    if (token != T_IDENT) die("& needs a variable\n");
    char name[MAX_NAME];
    long length = ident_length;
    long i;
    for (i = 0; i < length; i++) name[i] = ident_value[i];
    next_token();
    long slot = find_local(name, length);
    if (slot < 0) die("& needs a local variable\n");
    int type = local_types[slot];
    if (type >= TY_STRUCT_BASE && type < TY_PTR_STRUCT_BASE) {
      load_local(slot);
      return (int)(TY_PTR_STRUCT_BASE + (type - TY_STRUCT_BASE));
    }
    if (is_integer(type)) {
      int pointee = type == TY_INT ? TY_INT32 : type;
      emit(0x48); emit(0x8d); emit(0x85);
      emit_u32((u32)local_displacement(slot));
      return (int)(TY_PTR_SCALAR_BASE + pointee);
    }
    die("& needs a variable\n");
  }
  if (token == T_MINUS) {
    next_token();
    if (!is_integer(gen_unary())) die("cannot negate a pointer\n");
    emit(0x48);
    emit(0xf7);
    emit(0xd8);
    return TY_INT;
  }
  if (token == T_NOT) {
    next_token();
    gen_unary();
    emit_test();
    emit(0x0f);
    emit(0x94);
    emit(0xc0);
    emit(0x48);
    emit(0x0f);
    emit(0xb6);
    emit(0xc0);
    return TY_INT;
  }
  if (token == T_TILDE) {
    next_token();
    if (!is_integer(gen_unary())) die("cannot complement a pointer\n");
    emit(0x48);
    emit(0xf7);
    emit(0xd0);
    return TY_INT;
  }
  return gen_factor();
}

static int gen_term(void) {
  int left = gen_unary();
  while (token == T_STAR || token == T_SLASH || token == T_PERCENT) {
    if (!is_integer(left)) die("cannot divide a pointer\n");
    int operation = token;
    next_token();
    emit(0x50);
    int right = gen_unary();
    if (!is_integer(right)) die("cannot divide a pointer\n");
    emit(0x48);
    emit(0x89);
    emit(0xc1);
    emit(0x58);
    if (operation == T_STAR) {
      emit(0x48);
      emit(0x0f);
      emit(0xaf);
      emit(0xc1);
    } else {
      emit(0x48);
      emit(0x99);
      emit(0x48);
      emit(0xf7);
      emit(0xf9);
      if (operation == T_PERCENT) {
        emit(0x48);
        emit(0x89);
        emit(0xd0);
      }
    }
    left = TY_INT;
  }
  return left;
}

static int gen_additive(void) {
  int left = gen_term();
  while (token == T_PLUS || token == T_MINUS) {
    int operation = token;
    next_token();
    emit(0x50);
    int right = gen_term();
    if (left == TY_FNPTR || right == TY_FNPTR)
      die("cannot use function pointers in arithmetic\n");
    emit(0x48);
    emit(0x89);
    emit(0xc1);
    emit(0x58);
    if (!is_integer(left) && is_integer(right)) {
      long size = element_size(left);
      if (size != 1) {
        emit(0x48);
        emit(0x69);
        emit(0xc9);
        emit_u32((u32)size);
      }
      emit(0x48);
      emit(operation == T_PLUS ? 0x01 : 0x29);
      emit(0xc8);
    } else if (is_integer(left) && !is_integer(right) && operation == T_PLUS) {
      long size = element_size(right);
      if (size != 1) {
        emit(0x48);
        emit(0x69);
        emit(0xc0);
        emit_u32((u32)size);
      }
      emit(0x48);
      emit(0x01);
      emit(0xc8);
      left = right;
    } else if (is_integer(left) && is_integer(right)) {
      emit(0x48);
      emit(operation == T_PLUS ? 0x01 : 0x29);
      emit(0xc8);
      left = TY_INT;
    } else {
      die("invalid pointer arithmetic\n");
    }
  }
  return left;
}

static int is_comparison(int kind) {
  return kind == T_EQEQ || kind == T_NE || kind == T_LT || kind == T_LE ||
         kind == T_GT || kind == T_GE;
}

static int gen_shift(void) {
  int left = gen_additive();
  while (token == T_SHL || token == T_SHR) {
    int operation = token;
    next_token();
    emit(0x50);
    int right = gen_additive();
    if (!is_integer(left) || !is_integer(right)) die("shifts need integers\n");
    emit(0x48);
    emit(0x89);
    emit(0xc1);
    emit(0x58);
    emit(0x48);
    emit(0xd3);
    emit(operation == T_SHL ? 0xe0 : 0xf8);
    left = TY_INT;
  }
  return left;
}

static int gen_comparison(void) {
  int left = gen_shift();
  if (!is_comparison(token)) return left;
  int operation = token;
  next_token();
  emit(0x50);
  int right = gen_shift();
  if (!is_integer(left) || !is_integer(right)) {
    if (operation != T_EQEQ && operation != T_NE)
      die("only == and != compare pointers\n");
    if (!is_integer(left) && !is_integer(right) && left != right)
      die("pointer type mismatch\n");
  }
  emit(0x48);
  emit(0x89);
  emit(0xc1);
  emit(0x58);
  emit(0x48);
  emit(0x39);
  emit(0xc8);
  emit(0x0f);
  switch (operation) {
    case T_EQEQ: emit(0x94); break;
    case T_NE: emit(0x95); break;
    case T_LT: emit(0x9c); break;
    case T_LE: emit(0x9e); break;
    case T_GT: emit(0x9f); break;
    default: emit(0x9d); break;
  }
  emit(0xc0);
  emit(0x48);
  emit(0x0f);
  emit(0xb6);
  emit(0xc0);
  return TY_INT;
}

static void gen_putchar(void) {
  int type = gen_expr();
  if (!is_integer(type)) die("putchar needs an integer\n");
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
  int type = gen_expr();
  if (!is_integer(type)) die("exit needs an integer\n");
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

static void gen_puts(void) {
  int type = gen_expr();
  if (type != TY_PTR8) die("puts needs byte data\n");
  expect(T_SEMI, "expected ;\n");
  emit(0x48);
  emit(0x89);
  emit(0xc6);
  long loop = code_length;
  emit(0x8a);
  emit(0x06);
  emit(0x84);
  emit(0xc0);
  long done = emit_jcc(0x84);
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
  emit(0x48);
  emit(0xff);
  emit(0xc6);
  emit(0xe9);
  long displacement = loop - (code_length + 4);
  emit_u32((u32)displacement);
  patch_jump(done);
}

static void gen_if(void) {
  next_token();
  expect(T_LPAREN, "expected (\n");
  if (!is_integer(gen_expr())) die("condition must be an integer\n");
  expect(T_RPAREN, "expected )\n");
  emit_test();
  long otherwise = emit_jcc(0x84);
  gen_block();
  if (token == T_ELSE) {
    next_token();
    long done = emit_jmp();
    patch_jump(otherwise);
    gen_block();
    patch_jump(done);
  } else {
    patch_jump(otherwise);
  }
}

static void gen_do(void) {
  next_token();
  int saved_breaks = break_count;
  int saved_continues = continue_count;
  loop_depth++;
  long start = code_length;
  gen_block();
  long condition = code_length;
  int i;
  for (i = saved_continues; i < continue_count; i++)
    patch_jump_to(continue_positions[i], condition);
  continue_count = saved_continues;
  expect(T_WHILE, "expected while\n");
  expect(T_LPAREN, "expected (\n");
  if (!is_integer(gen_expr())) die("condition must be an integer\n");
  expect(T_RPAREN, "expected )\n");
  expect(T_SEMI, "expected ;\n");
  emit_test();
  long done = emit_jcc(0x84);
  emit(0xe9);
  long displacement = start - (code_length + 4);
  emit_u32((u32)displacement);
  long end = code_length;
  patch_jump_to(done, end);
  for (i = saved_breaks; i < break_count; i++)
    patch_jump_to(break_positions[i], end);
  break_count = saved_breaks;
  loop_depth--;
}

static void gen_while(void) {
  next_token();
  int saved_continues = continue_count;
  loop_depth++;
  long start = code_length;
  expect(T_LPAREN, "expected (\n");
  if (!is_integer(gen_expr())) die("condition must be an integer\n");
  expect(T_RPAREN, "expected )\n");
  emit_test();
  long done = emit_jcc(0x84);
  gen_block();
  emit(0xe9);
  long displacement = start - (code_length + 4);
  emit_u32((u32)displacement);
  patch_jump(done);
  int i;
  for (i = saved_continues; i < continue_count; i++)
    patch_jump_to(continue_positions[i], start);
  continue_count = saved_continues;
  loop_depth--;
}

static void gen_block(void) {
  if (scope_count >= MAX_SCOPES) die("too many scopes\n");
  scope_marks[scope_count++] = local_count;
  expect(T_LBRACE, "expected {\n");
  while (token != T_RBRACE) {
    if (token == T_EOF) die("expected }\n");
    gen_statement();
  }
  next_token();
  local_count = scope_marks[--scope_count];
}

static int gen_bit_and(void) {
  int left = gen_comparison();
  while (token == T_AMP) {
    next_token();
    emit(0x50);
    int right = gen_comparison();
    if (!is_integer(left) || !is_integer(right)) die("& needs integers\n");
    emit(0x48);
    emit(0x89);
    emit(0xc1);
    emit(0x58);
    emit(0x48);
    emit(0x21);
    emit(0xc8);
    left = TY_INT;
  }
  return left;
}

static int gen_bit_xor(void) {
  int left = gen_bit_and();
  while (token == T_CARET) {
    next_token();
    emit(0x50);
    int right = gen_bit_and();
    if (!is_integer(left) || !is_integer(right)) die("^ needs integers\n");
    emit(0x48);
    emit(0x89);
    emit(0xc1);
    emit(0x58);
    emit(0x48);
    emit(0x31);
    emit(0xc8);
    left = TY_INT;
  }
  return left;
}

static int gen_bit_or(void) {
  int left = gen_bit_xor();
  while (token == T_PIPE) {
    next_token();
    emit(0x50);
    int right = gen_bit_xor();
    if (!is_integer(left) || !is_integer(right)) die("| needs integers\n");
    emit(0x48);
    emit(0x89);
    emit(0xc1);
    emit(0x58);
    emit(0x48);
    emit(0x09);
    emit(0xc8);
    left = TY_INT;
  }
  return left;
}

static int gen_and(void) {
  int left = gen_bit_or();
  while (token == T_AND) {
    next_token();
    emit_test();
    long false1 = emit_jcc(0x84);
    int right = gen_bit_or();
    if (!is_integer(left) || !is_integer(right)) die("&& needs integers\n");
    emit_test();
    long false2 = emit_jcc(0x84);
    emit(0xb8);
    emit_u32(1);
    long done = emit_jmp();
    patch_jump_to(false1, code_length);
    patch_jump_to(false2, code_length);
    emit(0x31);
    emit(0xc0);
    patch_jump_to(done, code_length);
    left = TY_INT;
  }
  return left;
}

static int gen_or(void) {
  int left = gen_and();
  while (token == T_OR) {
    next_token();
    emit_test();
    long true1 = emit_jcc(0x85);
    int right = gen_and();
    if (!is_integer(left) || !is_integer(right)) die("|| needs integers\n");
    emit_test();
    long true2 = emit_jcc(0x85);
    emit(0x31);
    emit(0xc0);
    long done = emit_jmp();
    patch_jump_to(true1, code_length);
    patch_jump_to(true2, code_length);
    emit(0xb8);
    emit_u32(1);
    patch_jump_to(done, code_length);
    left = TY_INT;
  }
  return left;
}

static int gen_expr(void) {
  return gen_or();
}

static void gen_for_step(void) {
  if (token == T_SEMI) {
    next_token();
    return;
  }
  if (token != T_IDENT) {
    gen_expr();
    return;
  }
  char name[MAX_NAME];
  long length = ident_length;
  long i;
  for (i = 0; i < length; i++) name[i] = ident_value[i];
  next_token();
  if (token == T_EQUAL) {
    next_token();
    gen_expr();
    long index = find_local(name, length);
    if (index >= 0) {
      store_local(index);
      return;
    }
    long global = find_global(name, length);
    if (global >= 0) {
      emit_store_global_typed(global_offsets[global], global_types[global]);
      return;
    }
    die("undefined variable\n");
  }
  if (token == T_LPAREN) {
    long slot = find_local(name, length);
    if (slot >= 0) {
      gen_indirect_call(slot);
      return;
    }
    gen_call(name, length);
    return;
  }
  die("invalid for step\n");
}

static void gen_for(void) {
  next_token();
  expect(T_LPAREN, "expected (\n");
  int saved_breaks = break_count;
  int saved_continues = continue_count;
  loop_depth++;
  if (token == T_SEMI) next_token();
  else gen_statement();
  long start = code_length;
  long zero = -1;
  if (token != T_SEMI) {
    if (!is_integer(gen_expr())) die("for condition must be an integer\n");
    emit_test();
    zero = emit_jcc(0x84);
  }
  expect(T_SEMI, "expected ;\n");
  long to_body = emit_jmp();
  long step = code_length;
  gen_for_step();
  expect(T_RPAREN, "expected )\n");
  long to_start = emit_jmp();
  patch_jump_to(to_start, start);
  patch_jump_to(to_body, code_length);
  gen_block();
  long to_step = emit_jmp();
  patch_jump_to(to_step, step);
  long end = code_length;
  if (zero >= 0) patch_jump_to(zero, end);
  int i;
  for (i = saved_continues; i < continue_count; i++)
    patch_jump_to(continue_positions[i], step);
  continue_count = saved_continues;
  for (i = saved_breaks; i < break_count; i++)
    patch_jump_to(break_positions[i], end);
  break_count = saved_breaks;
  loop_depth--;
}

static void gen_switch(void) {
  next_token();
  expect(T_LPAREN, "expected (\n");
  if (!is_integer(gen_expr())) die("switch needs an integer\n");
  expect(T_RPAREN, "expected )\n");
  expect(T_LBRACE, "expected {\n");
  long body_position = token_start;
  long case_values[MAX_SWITCH_CASES];
  int case_total = 0;
  int depth = 0;
  position = body_position;
  while (1) {
    next_token();
    if (token == T_EOF) die("unterminated switch\n");
    if (token == T_LBRACE) {
      depth++;
    } else if (token == T_RBRACE) {
      if (depth == 0) break;
      depth--;
    } else if (depth == 0) {
      if (token == T_CASE) {
        next_token();
        long value = 0;
        if (token == T_NUMBER) {
          value = number_value;
        } else if (token == T_IDENT) {
          long constant = find_constant(ident_value, ident_length);
          if (constant < 0) die("switch case must be constant\n");
          value = const_values[constant];
        } else {
          die("switch case must be constant\n");
        }
        if (case_total >= MAX_SWITCH_CASES) die("too many switch cases\n");
        case_values[case_total++] = value;
      }
    }
  }
  position = body_position;
  next_token();
  long case_jumps[MAX_SWITCH_CASES];
  int i;
  for (i = 0; i < case_total; i++) {
    emit(0x48);
    emit(0x3d);
    emit_u32((u32)case_values[i]);
    case_jumps[i] = emit_jcc(0x84);
  }
  long default_jump = emit_jmp();
  int saved_breaks = break_count;
  int seen = 0;
  int default_done = 0;
  while (token != T_RBRACE) {
    if (token == T_CASE) {
      next_token();
      if (token == T_NUMBER || token == T_IDENT) next_token();
      else die("expected case value\n");
      expect(T_COLON, "expected :\n");
      if (seen >= case_total) die("unexpected case\n");
      patch_jump_to(case_jumps[seen], code_length);
      seen++;
      continue;
    }
    if (token == T_DEFAULT) {
      next_token();
      expect(T_COLON, "expected :\n");
      patch_jump_to(default_jump, code_length);
      default_done = 1;
      continue;
    }
    gen_statement();
  }
  next_token();
  long end = code_length;
  if (!default_done) patch_jump_to(default_jump, end);
  for (i = saved_breaks; i < break_count; i++)
    patch_jump_to(break_positions[i], end);
  break_count = saved_breaks;
}

static long find_label(char *name, long length) {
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

static void define_label(char *name, long length) {
  if (find_label(name, length) >= 0) die("duplicate label\n");
  if (label_count >= MAX_LABELS) die("too many labels\n");
  long i;
  for (i = 0; i < length; i++) label_names[label_count][i] = name[i];
  label_lengths[label_count] = length;
  label_positions[label_count] = code_length;
  label_count++;
}

static void emit_goto(char *name, long length) {
  if (goto_count >= MAX_GOTOS) die("too many gotos\n");
  long i;
  for (i = 0; i < length; i++) goto_names[goto_count][i] = name[i];
  goto_lengths[goto_count] = length;
  goto_positions[goto_count] = emit_jmp();
  goto_count++;
}

static void resolve_labels(void) {
  long i;
  for (i = 0; i < goto_count; i++) {
    long label = find_label(goto_names[i], goto_lengths[i]);
    if (label < 0) die("undefined label\n");
    patch_jump_to(goto_positions[i], label_positions[label]);
  }
}

static int peek_token(void) {
  long saved_position = position;
  long saved_token_start = token_start;
  int saved_token = token;
  long saved_number = number_value;
  char saved_ident[MAX_NAME];
  long saved_length = ident_length;
  long i;
  for (i = 0; i < saved_length; i++) saved_ident[i] = ident_value[i];
  next_token();
  int result = token;
  position = saved_position;
  token_start = saved_token_start;
  token = saved_token;
  number_value = saved_number;
  ident_length = saved_length;
  for (i = 0; i < saved_length; i++) ident_value[i] = saved_ident[i];
  return result;
}

static void gen_statement(void) {
  if (token == T_SEMI) {
    next_token();
    return;
  }
  if (token == T_IDENT && peek_token() == T_COLON) {
    char name[MAX_NAME];
    long length = ident_length;
    long i;
    for (i = 0; i < length; i++) name[i] = ident_value[i];
    next_token();
    next_token();
    define_label(name, length);
    return;
  }
  if (token == T_GOTO) {
    next_token();
    if (token != T_IDENT) die("expected label name\n");
    char name[MAX_NAME];
    long length = ident_length;
    long i;
    for (i = 0; i < length; i++) name[i] = ident_value[i];
    next_token();
    expect(T_SEMI, "expected ;\n");
    emit_goto(name, length);
    return;
  }
  if (token == T_LET) {
    next_token();
    if (token != T_IDENT) die("expected variable name\n");
    char name[MAX_NAME];
    long length = ident_length;
    long i;
    for (i = 0; i < length; i++) name[i] = ident_value[i];
    next_token();
    if (token == T_COLON) {
      next_token();
      int decl_type = parse_type();
      int elem_type = decl_type;
      long rows = 0;
      long cols = 0;
      int dims = 0;
      if (token == T_LBRACKET) {
        next_token();
        rows = parse_const_expr();
        expect(T_RBRACKET, "expected ]\n");
        dims = 1;
        if (token == T_LBRACKET) {
          next_token();
          cols = parse_const_expr();
          expect(T_RBRACKET, "expected ]\n");
          dims = 2;
        }
      }
      if (dims > 0) {
        long total = rows * (cols ? cols : 1);
        long offset = reserve_data(storage_size(elem_type) * total);
        for (i = 0; i < storage_size(elem_type) * total; i++)
          data[offset + i] = 0;
        if (token == T_EQUAL) {
          next_token();
          parse_array_initializer(elem_type, offset, rows, cols, dims);
        }
        expect(T_SEMI, "expected ;\n");
        int array_type = dims == 2 ? TY_ARRAY2_BASE + elem_type
                                   : TY_ARRAY_BASE + elem_type;
        long slot = add_local(name, length, array_type);
        local_cols[slot] = cols;
        emit_data_address(offset);
        store_local(slot);
        return;
      }
      expect(T_EQUAL, "expected =\n");
      int value_type = gen_expr();
      expect(T_SEMI, "expected ;\n");
      long slot = add_local(name, length, decl_type);
      store_local(slot);
      return;
    }
    expect(T_EQUAL, "expected =\n");
    int type = gen_expr();
    expect(T_SEMI, "expected ;\n");
    long start = scope_count ? scope_marks[scope_count - 1] : 0;
    for (i = start; i < local_count; i++) {
      if (local_lengths[i] != length) continue;
      long j;
      int same = 1;
      for (j = 0; j < length; j++)
        if (local_names[i][j] != name[j]) { same = 0; break; }
      if (same) die("duplicate variable in scope\n");
    }
    long index = add_local(name, length, type);
    store_local(index);
    return;
  }
  if (token == T_STAR) {
    next_token();
    int pointer_type = gen_unary();
    if (pointer_type < TY_PTR_SCALAR_BASE)
      die("* needs a scalar pointer\n");
    int pointee = pointer_type - TY_PTR_SCALAR_BASE;
    emit(0x50);
    expect(T_EQUAL, "expected =\n");
    if (!is_integer(gen_expr())) die("stored value must be an integer\n");
    expect(T_SEMI, "expected ;\n");
    emit(0x48);
    emit(0x89);
    emit(0xc2);
    emit(0x58);
    if (pointee == TY_CHAR) { emit(0x88); emit(0x10); }
    else if (pointee == TY_SHORT) { emit(0x66); emit(0x89); emit(0x10); }
    else if (pointee == TY_INT32) { emit(0x89); emit(0x10); }
    else { emit(0x48); emit(0x89); emit(0x10); }
    return;
  }
  if (token == T_IDENT) {
    char name[MAX_NAME];
    long length = ident_length;
    long i;
    for (i = 0; i < length; i++) name[i] = ident_value[i];
    next_token();
    if (token == T_LPAREN) {
      long slot = find_local(name, length);
      if (slot >= 0) gen_indirect_call(slot);
      else gen_call(name, length);
      expect(T_SEMI, "expected ;\n");
      return;
    }
    long index = find_local(name, length);
    if (index < 0) {
      long global = find_global(name, length);
      if (global >= 0) {
        if (token == T_LBRACKET) {
          int gt = global_types[global];
          int is2d = 0;
          long row_cols = 0;
          int elem;
          long size;
          if (gt >= TY_PTR_SCALAR_BASE) {
            elem = gt - TY_PTR_SCALAR_BASE;
            size = storage_size(elem);
          } else if (gt >= TY_ARRAY2_BASE) {
            elem = gt - TY_ARRAY2_BASE;
            size = storage_size(elem);
            is2d = 1;
            row_cols = global_cols[global];
          } else if (gt >= TY_ARRAY_BASE) {
            elem = gt - TY_ARRAY_BASE;
            size = storage_size(elem);
          } else {
            die("global is not an array\n");
            elem = TY_CHAR;
            size = 1;
          }
          next_token();
          emit_data_address(global_offsets[global]);
          emit(0x50);
          if (is2d) {
            if (!is_integer(gen_expr())) die("index must be an integer\n");
            emit(0x50);
            expect(T_RBRACKET, "expected ]\n");
            expect(T_LBRACKET, "expected [\n");
            if (!is_integer(gen_expr())) die("index must be an integer\n");
            emit(0x59);
            if (row_cols != 1) {
              emit(0x48);
              emit(0x69);
              emit(0xc9);
              emit_u32((u32)row_cols);
            }
            emit(0x48);
            emit(0x01);
            emit(0xc1);
            emit(0x51);
            expect(T_RBRACKET, "expected ]\n");
          } else {
            if (!is_integer(gen_expr())) die("index must be an integer\n");
            emit(0x50);
            expect(T_RBRACKET, "expected ]\n");
          }
          expect(T_EQUAL, "expected =\n");
          if (!is_integer(gen_expr())) die("stored value must be an integer\n");
          emit(0x48);
          emit(0x89);
          emit(0xc2);
          emit(0x59);
          emit(0x58);
          if (size != 1) {
            emit(0x48);
            emit(0x69);
            emit(0xc9);
            emit_u32((u32)size);
          }
          if (elem == TY_CHAR) {
            emit(0x88);
            emit(0x14);
            emit(0x08);
          } else if (elem == TY_SHORT) {
            emit(0x66);
            emit(0x89);
            emit(0x14);
            emit(0x08);
          } else if (elem == TY_INT32) {
            emit(0x89);
            emit(0x14);
            emit(0x08);
          } else {
            emit(0x48);
            emit(0x89);
            emit(0x14);
            emit(0x08);
          }
          expect(T_SEMI, "expected ;\n");
          return;
        }
        expect(T_EQUAL, "expected =\n");
        int value_type = gen_expr();
        expect(T_SEMI, "expected ;\n");
        emit_store_global_typed(global_offsets[global], global_types[global]);
        return;
      }
      die("undefined variable\n");
    }
    if (token == T_DOT || token == T_ARROW) {
      int base_type = local_types[index];
      long id;
      if (base_type >= TY_PTR_STRUCT_BASE) id = base_type - TY_PTR_STRUCT_BASE;
      else if (base_type >= TY_STRUCT_BASE) id = base_type - TY_STRUCT_BASE;
      else die("field access on non-struct\n");
      next_token();
      if (token != T_IDENT) die("expected field name\n");
      long field = find_field(id, ident_value, ident_length);
      if (field < 0) die("unknown field\n");
      int field_type = field_types[id][field];
      if (field_type >= TY_STRUCT_BASE && field_type < TY_PTR_STRUCT_BASE)
        die("cannot assign an inline struct field\n");
      long field_offset = field_offsets[id][field];
      next_token();
      expect(T_EQUAL, "expected =\n");
      load_local(index);
      emit(0x50);
      if (!types_compatible(gen_expr(), field_type)) die("field type mismatch\n");
      expect(T_SEMI, "expected ;\n");
      emit(0x48);
      emit(0x89);
      emit(0xc2);
      emit(0x58);
      emit_store_field(field_type, field_offset);
      return;
    }
    if (token == T_LBRACKET) {
      int type = local_types[index];
      int elem = TY_CHAR;
      long size = 1;
      int is2d = 0;
      long row_cols = 0;
      if (type >= TY_PTR_SCALAR_BASE) {
        elem = type - TY_PTR_SCALAR_BASE;
        size = storage_size(elem);
      } else if (type >= TY_ARRAY2_BASE) {
        elem = type - TY_ARRAY2_BASE;
        size = storage_size(elem);
        is2d = 1;
        row_cols = local_cols[index];
      } else if (type >= TY_ARRAY_BASE) {
        elem = type - TY_ARRAY_BASE;
        size = storage_size(elem);
      } else if (type == TY_PTR8) {
        elem = TY_CHAR;
        size = 1;
      } else if (type == TY_PTR64) {
        elem = TY_LONG;
        size = 8;
      } else if (!is_integer(type)) {
        die("cannot index this value\n");
      } else {
        elem = TY_CHAR;
        size = 1;
      }
      next_token();
      load_local(index);
      emit(0x50);
      if (is2d) {
        if (!is_integer(gen_expr())) die("index must be an integer\n");
        emit(0x50);
        expect(T_RBRACKET, "expected ]\n");
        expect(T_LBRACKET, "expected [\n");
        if (!is_integer(gen_expr())) die("index must be an integer\n");
        emit(0x59);
        if (row_cols != 1) {
          emit(0x48);
          emit(0x69);
          emit(0xc9);
          emit_u32((u32)row_cols);
        }
        emit(0x48);
        emit(0x01);
        emit(0xc1);
        emit(0x51);
        expect(T_RBRACKET, "expected ]\n");
      } else {
        if (!is_integer(gen_expr())) die("index must be an integer\n");
        emit(0x50);
        expect(T_RBRACKET, "expected ]\n");
      }
      expect(T_EQUAL, "expected =\n");
      if (!is_integer(gen_expr())) die("stored value must be an integer\n");
      emit(0x48);
      emit(0x89);
      emit(0xc2);
      emit(0x59);
      emit(0x58);
      if (size != 1) {
        emit(0x48);
        emit(0x69);
        emit(0xc9);
        emit_u32((u32)size);
      }
      if (elem == TY_CHAR) {
        emit(0x88);
        emit(0x14);
        emit(0x08);
      } else if (elem == TY_SHORT) {
        emit(0x66);
        emit(0x89);
        emit(0x14);
        emit(0x08);
      } else if (elem == TY_INT32) {
        emit(0x89);
        emit(0x14);
        emit(0x08);
      } else {
        emit(0x48);
        emit(0x89);
        emit(0x14);
        emit(0x08);
      }
      expect(T_SEMI, "expected ;\n");
      return;
    }
    expect(T_EQUAL, "expected =\n");
    int type = gen_expr();
    if (!types_compatible(local_types[index], type)) die("type mismatch\n");
    expect(T_SEMI, "expected ;\n");
    store_local(index);
    return;
  }
  if (token == T_PUTCHAR) {
    next_token();
    gen_putchar();
    return;
  }
  if (token == T_PUTS) {
    next_token();
    gen_puts();
    return;
  }
  if (token == T_WRITE) {
    next_token();
    expect(T_LPAREN, "expected (\n");
    if (gen_expr() != TY_PTR8) die("write needs byte data\n");
    emit(0x50);
    expect(T_COMMA, "expected ,\n");
    if (!is_integer(gen_expr())) die("write needs an integer length\n");
    emit(0x48);
    emit(0x89);
    emit(0xc2);
    emit(0x5e);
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
    expect(T_RPAREN, "expected )\n");
    expect(T_SEMI, "expected ;\n");
    return;
  }
  if (token == T_FREE) {
    next_token();
    if (is_integer(gen_expr())) die("free needs a pointer\n");
    expect(T_SEMI, "expected ;\n");
    emit(0x48);
    emit(0x85);
    emit(0xc0);
    long zero = emit_jcc(0x84);
    emit(0x48);
    emit(0x83);
    emit(0xe8);
    emit(0x10);
    emit_absolute_address_r9(free_head_offset);
    emit(0x45);
    emit(0x31);
    emit(0xc0);
    long loop = code_length;
    emit(0x49);
    emit(0x8b);
    emit(0x11);
    emit(0x48);
    emit(0x85);
    emit(0xd2);
    long insert1 = emit_jcc(0x84);
    emit(0x48);
    emit(0x39);
    emit(0xc2);
    long insert2 = emit_jcc(0x83);
    emit(0x49);
    emit(0x89);
    emit(0xd0);
    emit(0x49);
    emit(0x89);
    emit(0xd1);
    emit(0xe9);
    long back = loop - (code_length + 4);
    emit_u32((u32)back);
    patch_jump_to(insert1, code_length);
    patch_jump_to(insert2, code_length);
    emit(0x48);
    emit(0x89);
    emit(0x10);
    emit(0x49);
    emit(0x89);
    emit(0x01);
    emit(0x48);
    emit(0x85);
    emit(0xd2);
    long afternext1 = emit_jcc(0x84);
    emit(0x4c);
    emit(0x8b);
    emit(0x50);
    emit(0x08);
    emit(0x4e);
    emit(0x8d);
    emit(0x1c);
    emit(0x10);
    emit(0x49);
    emit(0x39);
    emit(0xd3);
    long afternext2 = emit_jcc(0x85);
    emit(0x4c);
    emit(0x8b);
    emit(0x5a);
    emit(0x08);
    emit(0x4d);
    emit(0x01);
    emit(0xda);
    emit(0x4c);
    emit(0x89);
    emit(0x50);
    emit(0x08);
    emit(0x4c);
    emit(0x8b);
    emit(0x1a);
    emit(0x4c);
    emit(0x89);
    emit(0x18);
    patch_jump_to(afternext1, code_length);
    patch_jump_to(afternext2, code_length);
    emit(0x4d);
    emit(0x85);
    emit(0xc0);
    long done1 = emit_jcc(0x84);
    emit(0x4d);
    emit(0x8b);
    emit(0x50);
    emit(0x08);
    emit(0x4f);
    emit(0x8d);
    emit(0x1c);
    emit(0x10);
    emit(0x49);
    emit(0x39);
    emit(0xc3);
    long done2 = emit_jcc(0x85);
    emit(0x4c);
    emit(0x8b);
    emit(0x50);
    emit(0x08);
    emit(0x4d);
    emit(0x01);
    emit(0x50);
    emit(0x08);
    emit(0x4c);
    emit(0x8b);
    emit(0x18);
    emit(0x4d);
    emit(0x89);
    emit(0x18);
    patch_jump_to(done1, code_length);
    patch_jump_to(done2, code_length);
    patch_jump_to(zero, code_length);
    return;
  }
  if (token == T_EXIT) {
    next_token();
    gen_exit();
    return;
  }
  if (token == T_FOR) {
    gen_for();
    return;
  }
  if (token == T_SWITCH) {
    gen_switch();
    return;
  }
  if (token == T_BREAK) {
    next_token();
    expect(T_SEMI, "expected ;\n");
    if (break_count >= MAX_BREAKS) die("too many breaks\n");
    break_positions[break_count++] = emit_jmp();
    return;
  }
  if (token == T_CONTINUE) {
    next_token();
    expect(T_SEMI, "expected ;\n");
    if (loop_depth == 0) die("continue outside a loop\n");
    if (continue_count >= MAX_BREAKS) die("too many continues\n");
    continue_positions[continue_count++] = emit_jmp();
    return;
  }
  if (token == T_DO) {
    gen_do();
    return;
  }
  if (token == T_IF) {
    gen_if();
    return;
  }
  if (token == T_WHILE) {
    gen_while();
    return;
  }
  if (token == T_RETURN) {
    if (!in_function) die("return outside a function\n");
    next_token();
    if (!types_compatible(gen_expr(), current_return_type)) die("return type mismatch\n");
    expect(T_SEMI, "expected ;\n");
    if (return_count >= MAX_FIXUPS) die("too many returns\n");
    return_jumps[return_count++] = emit_jmp();
    return;
  }
  die("expected statement\n");
}

static int parse_type(void) {
  if (token == T_PTR) {
    next_token();
    expect(T_LPAREN, "expected (\n");
    int inner = parse_type();
    expect(T_RPAREN, "expected )\n");
    if (inner >= TY_STRUCT_BASE && inner < TY_PTR_STRUCT_BASE)
      return (int)(TY_PTR_STRUCT_BASE + (inner - TY_STRUCT_BASE));
    if (is_integer(inner) || inner == TY_PTR8 || inner == TY_PTR64)
      return (int)(TY_PTR_SCALAR_BASE + inner);
    die("unsupported pointer target\n");
  }
  if (token == T_FNPTR) {
    next_token();
    return TY_FNPTR;
  }
  if (token != T_IDENT) die("expected type\n");
  int type;
  if (keyword(ident_value, ident_length, "char"))
    type = TY_CHAR;
  else if (keyword(ident_value, ident_length, "short"))
    type = TY_SHORT;
  else if (keyword(ident_value, ident_length, "int"))
    type = TY_INT32;
  else if (keyword(ident_value, ident_length, "long"))
    type = TY_LONG;
  else if (keyword(ident_value, ident_length, "ptr8"))
    type = TY_PTR8;
  else if (keyword(ident_value, ident_length, "ptr64"))
    type = TY_PTR64;
  else if (keyword(ident_value, ident_length, "fnptr"))
    type = TY_FNPTR;
  else {
    long alias = find_typedef(ident_value, ident_length);
    if (alias >= 0) {
      type = (int)alias;
    } else {
      long id = find_struct(ident_value, ident_length);
      if (id < 0) die("unknown type\n");
      type = (int)(TY_STRUCT_BASE + id);
    }
  }
  next_token();
  return type;
}

static void parse_struct(void) {
  next_token();
  if (token != T_IDENT) die("expected struct name\n");
  char name[MAX_NAME];
  long length = ident_length;
  long i;
  for (i = 0; i < length; i++) name[i] = ident_value[i];
  if (find_struct(name, length) >= 0) die("duplicate struct\n");
  if (struct_count >= MAX_STRUCTS) die("too many structs\n");
  next_token();
  expect(T_LBRACE, "expected {\n");
  long fields = 0;
  while (token != T_RBRACE) {
    if (token != T_IDENT) die("expected field name\n");
    if (fields >= MAX_FIELDS) die("too many fields\n");
    long field_length = ident_length;
    for (i = 0; i < field_length; i++)
      field_names[struct_count][fields][i] = ident_value[i];
    field_lengths[struct_count][fields] = field_length;
    next_token();
    expect(T_COLON, "expected :\n");
    field_types[struct_count][fields] = parse_type();
    expect(T_SEMI, "expected ;\n");
    fields++;
  }
  next_token();
  long offset = 0;
  long field;
  for (field = 0; field < fields; field++) {
    int type = field_types[struct_count][field];
    long size = storage_size(type);
    long alignment = size < 8 ? size : 8;
    if (alignment < 1) alignment = 1;
    offset = (offset + alignment - 1) / alignment * alignment;
    field_offsets[struct_count][field] = offset;
    field_sizes[struct_count][field] = size;
    offset += size;
  }
  offset = (offset + 7) & ~7L;
  struct_sizes[struct_count] = offset;
  for (i = 0; i < length; i++) struct_names[struct_count][i] = name[i];
  struct_lengths[struct_count] = length;
  struct_field_counts[struct_count] = fields;
  struct_count++;
}

static void gen_function(void) {
  next_token();
  if (token != T_IDENT) die("expected function name\n");
  char name[MAX_NAME];
  long length = ident_length;
  long i;
  for (i = 0; i < length; i++) name[i] = ident_value[i];
  next_token();
  expect(T_LPAREN, "expected (\n");
  local_count = 0;
  max_local_count = 0;
  long params = 0;
  int variadic = 0;
  int param_types[MAX_PARAMS];
  if (token != T_RPAREN) {
    while (1) {
      if (token == T_DOT) {
        next_token();
        if (token != T_DOT) die("expected ... \n");
        next_token();
        if (token != T_DOT) die("expected ... \n");
        next_token();
        variadic = 1;
        break;
      }
      if (token != T_IDENT) die("expected parameter name\n");
      if (params >= MAX_PARAMS) die("too many parameters\n");
      char parameter[MAX_NAME];
      long parameter_length = ident_length;
      long i;
      for (i = 0; i < parameter_length; i++) parameter[i] = ident_value[i];
      int type = TY_INT;
      next_token();
      if (token == T_COLON) {
        next_token();
        type = parse_type();
      }
      param_types[params] = type;
      add_local(parameter, parameter_length, type);
      params++;
      if (token == T_COMMA) {
        next_token();
        continue;
      }
      break;
    }
  }
  expect(T_RPAREN, "expected )\n");
  int return_type = TY_INT;
  if (token == T_ARROW) {
    next_token();
    return_type = parse_type();
  }
  long function_index = find_function(name, length);
  if (token == T_SEMI) {
    if (function_index >= 0) die("duplicate function\n");
    function_index = register_function(name, length, params, return_type,
                                       variadic);
    func_defined[function_index] = 0;
    for (i = 0; i < params; i++)
      func_param_types[function_index][i] = param_types[i];
    next_token();
    return;
  }
  if (function_index >= 0) {
    if (func_defined[function_index]) die("duplicate function\n");
    func_params[function_index] = params;
    func_return_types[function_index] = return_type;
    func_variadic[function_index] = variadic;
    for (i = 0; i < params; i++)
      func_param_types[function_index][i] = param_types[i];
    func_address[function_index] = code_length;
    func_defined[function_index] = 1;
  } else {
    function_index = register_function(name, length, params, return_type,
                                       variadic);
    for (i = 0; i < params; i++)
      func_param_types[function_index][i] = param_types[i];
  }
  emit_prologue();
  if (variadic) {
    for (i = 0; i < params; i++) {
      emit(0x48);
      emit(0x8b);
      emit(0x4d);
      emit(0x10);
      emit(0x48);
      emit(0x83);
      emit(0xc1);
      emit((u8)(params - i));
      emit(0x48);
      emit(0x8b);
      emit(0x44);
      emit(0xcd);
      emit(0x10);
      store_local(i);
    }
  } else {
    for (i = 0; i < params; i++) {
      load_at_rbp(parameter_displacement(i, params));
      store_local(i);
    }
  }
  in_function = 1;
  return_count = 0;
  current_return_type = return_type;
  gen_block();
  long epilogue = code_length;
  emit(0xc9);
  emit(0xc3);
  for (i = 0; i < return_count; i++) patch_jump_to(return_jumps[i], epilogue);
  patch_frame();
  in_function = 0;
  current_return_type = TY_INT;
}

static void resolve_calls(void) {
  long i;
  for (i = 0; i < address_count; i++) {
    long index = find_function(address_names[i], address_lengths[i]);
    if (index < 0 || !func_defined[index]) die("undefined function\n");
    u32 value = (u32)(0x400078 + func_address[index]);
    long at = address_positions[i];
    code[at] = (u8)(value & 0xff);
    code[at + 1] = (u8)((value >> 8) & 0xff);
    code[at + 2] = (u8)((value >> 16) & 0xff);
    code[at + 3] = (u8)((value >> 24) & 0xff);
  }
  for (i = 0; i < call_count; i++) {
    long index = find_function(call_names[i], call_lengths[i]);
    if (index < 0 || !func_defined[index]) die("undefined function\n");
    if (func_variadic[index]) {
      if (call_args[i] < func_params[index])
        die("wrong number of arguments\n");
    } else if (func_params[index] != call_args[i]) {
      die("wrong number of arguments\n");
    }
    long j;
    for (j = 0; j < call_args[i]; j++) {
      if (!types_compatible(func_param_types[index][j], call_arg_types[i][j]))
        die("argument type mismatch\n");
    }
    if (call_forward[i] && !is_integer(func_return_types[index]))
      die("forward call requires int return\n");
    patch_jump_to(call_positions[i], func_address[index]);
  }
}

static int declared_function(char *name, long length) {
  long i;
  for (i = 0; i < declared_count; i++) {
    if (declared_lengths[i] != length) continue;
    long j;
    int same = 1;
    for (j = 0; j < length; j++)
      if (declared_names[i][j] != name[j]) { same = 0; break; }
    if (same) return 1;
  }
  return 0;
}

static void scan_functions(void) {
  position = 0;
  token = T_EOF;
  while (1) {
    next_token();
    if (token == T_EOF) break;
    if (token == T_FN) {
      next_token();
      if (token != T_IDENT) die("expected function name\n");
      if (declared_count >= MAX_FUNCS) die("too many functions\n");
      long i;
      for (i = 0; i < ident_length; i++)
        declared_names[declared_count][i] = ident_value[i];
      declared_lengths[declared_count] = ident_length;
      declared_count++;
    }
  }
  position = 0;
  token = T_EOF;
}

static long parse_const_expr(void);

static long parse_const_factor(void) {
  if (token == T_NUMBER) {
    long value = number_value;
    next_token();
    return value;
  }
  if (token == T_LPAREN) {
    next_token();
    long value = parse_const_expr();
    expect(T_RPAREN, "expected )\n");
    return value;
  }
  if (token == T_IDENT) {
    long index = find_constant(ident_value, ident_length);
    if (index < 0) die("unknown constant\n");
    long value = const_values[index];
    next_token();
    return value;
  }
  die("expected constant expression\n");
  return 0;
}

static long parse_const_term(void) {
  long value = parse_const_factor();
  while (token == T_STAR || token == T_SLASH || token == T_PERCENT) {
    int operation = token;
    next_token();
    long right = parse_const_factor();
    if (operation == T_STAR) {
      value = value * right;
    } else {
      if (right == 0) die("division by zero\n");
      if (operation == T_SLASH) value = value / right;
      else value = value % right;
    }
  }
  return value;
}

static long parse_const_expr(void) {
  long value = parse_const_term();
  while (token == T_PLUS || token == T_MINUS) {
    int operation = token;
    next_token();
    long right = parse_const_term();
    value = operation == T_PLUS ? value + right : value - right;
  }
  return value;
}

static void parse_const(void) {
  next_token();
  if (token == T_GLOBAL) next_token();
  if (token != T_IDENT) die("expected constant name\n");
  char name[MAX_NAME];
  long length = ident_length;
  long i;
  for (i = 0; i < length; i++) name[i] = ident_value[i];
  if (find_constant(name, length) >= 0) die("duplicate constant\n");
  if (const_count >= MAX_CONSTS) die("too many constants\n");
  next_token();
  if (token == T_COLON) {
    next_token();
    parse_type();
  }
  expect(T_EQUAL, "expected =\n");
  long value = parse_const_expr();
  expect(T_SEMI, "expected ;\n");
  for (i = 0; i < length; i++) const_names[const_count][i] = name[i];
  const_lengths[const_count] = length;
  const_values[const_count] = value;
  const_count++;
}

static void parse_enum(void) {
  next_token();
  if (token != T_IDENT) die("expected enum name\n");
  next_token();
  expect(T_LBRACE, "expected {\n");
  long value = 0;
  while (token != T_RBRACE) {
    if (token != T_IDENT) die("expected enumerator\n");
    char name[MAX_NAME];
    long length = ident_length;
    long i;
    for (i = 0; i < length; i++) name[i] = ident_value[i];
    if (find_constant(name, length) >= 0) die("duplicate constant\n");
    if (const_count >= MAX_CONSTS) die("too many constants\n");
    next_token();
    if (token == T_EQUAL) {
      next_token();
      value = parse_const_expr();
    }
    for (i = 0; i < length; i++) const_names[const_count][i] = name[i];
    const_lengths[const_count] = length;
    const_values[const_count] = value;
    const_count++;
    value++;
    if (token == T_COMMA) {
      next_token();
      continue;
    }
    break;
  }
  expect(T_RBRACE, "expected }\n");
}

static void parse_union(void) {
  next_token();
  if (token != T_IDENT) die("expected union name\n");
  char name[MAX_NAME];
  long length = ident_length;
  long i;
  for (i = 0; i < length; i++) name[i] = ident_value[i];
  if (find_struct(name, length) >= 0) die("duplicate struct\n");
  if (struct_count >= MAX_STRUCTS) die("too many structs\n");
  next_token();
  expect(T_LBRACE, "expected {\n");
  long fields = 0;
  while (token != T_RBRACE) {
    if (token != T_IDENT) die("expected field name\n");
    if (fields >= MAX_FIELDS) die("too many fields\n");
    long field_length = ident_length;
    for (i = 0; i < field_length; i++)
      field_names[struct_count][fields][i] = ident_value[i];
    field_lengths[struct_count][fields] = field_length;
    next_token();
    expect(T_COLON, "expected :\n");
    field_types[struct_count][fields] = parse_type();
    expect(T_SEMI, "expected ;\n");
    fields++;
  }
  next_token();
  long size = 0;
  long field;
  for (field = 0; field < fields; field++) {
    field_offsets[struct_count][field] = 0;
    int type = field_types[struct_count][field];
    long field_size = storage_size(type);
    field_sizes[struct_count][field] = field_size;
    if (field_size > size) size = field_size;
  }
  size = (size + 7) & ~7L;
  struct_sizes[struct_count] = size;
  for (i = 0; i < length; i++) struct_names[struct_count][i] = name[i];
  struct_lengths[struct_count] = length;
  struct_field_counts[struct_count] = fields;
  struct_count++;
}

static void parse_typedef(void) {
  next_token();
  int type = parse_type();
  if (token != T_IDENT) die("expected typedef name\n");
  char name[MAX_NAME];
  long length = ident_length;
  long i;
  for (i = 0; i < length; i++) name[i] = ident_value[i];
  if (find_typedef(name, length) >= 0) die("duplicate typedef\n");
  if (typedef_count >= MAX_TYPEDEFS) die("too many typedefs\n");
  next_token();
  expect(T_SEMI, "expected ;\n");
  for (i = 0; i < length; i++) typedef_names[typedef_count][i] = name[i];
  typedef_lengths[typedef_count] = length;
  typedef_types[typedef_count] = type;
  typedef_count++;
}

static void write_element(int elem, long offset, long value) {
  long size = storage_size(elem);
  long i;
  for (i = 0; i < size; i++)
    data[offset + i] = (u8)(((unsigned long)value >> (8 * i)) & 0xff);
}

static void parse_array_initializer(int elem, long base_offset,
                                    long rows, long cols, int dims) {
  expect(T_LBRACKET, "expected [\n");
  long elem_size = storage_size(elem);
  if (dims == 2 && token == T_LBRACKET) {
    long r = 0;
    while (token != T_RBRACKET) {
      expect(T_LBRACKET, "expected [\n");
      long c = 0;
      while (token != T_RBRACKET) {
        if (r >= rows || c >= cols) die("too many array initializers\n");
        long value = parse_const_expr();
        write_element(elem, base_offset + (r * cols + c) * elem_size, value);
        c++;
        if (token == T_COMMA) next_token();
        else break;
      }
      expect(T_RBRACKET, "expected ]\n");
      r++;
      if (token == T_COMMA) next_token();
      else break;
    }
    expect(T_RBRACKET, "expected ]\n");
  } else {
    long total = rows * (cols ? cols : 1);
    long index = 0;
    while (token != T_RBRACKET) {
      if (index >= total) die("too many array initializers\n");
      long value = parse_const_expr();
      write_element(elem, base_offset + index * elem_size, value);
      index++;
      if (token == T_COMMA) next_token();
      else break;
    }
    expect(T_RBRACKET, "expected ]\n");
  }
}

static void parse_global(int is_extern) {
  next_token();
  if (token != T_IDENT) die("expected global name\n");
  char name[MAX_NAME];
  long length = ident_length;
  long i;
  for (i = 0; i < length; i++) name[i] = ident_value[i];
  if (find_constant(name, length) >= 0) die("duplicate global\n");
  long existing = find_global(name, length);
  if (!is_extern && existing >= 0 && !global_tentative[existing])
    die("duplicate global\n");
  next_token();
  int type = TY_INT;
  int elem_type = TY_INT;
  long rows = 0;
  long cols = 0;
  int dims = 0;
  if (token == T_COLON) {
    next_token();
    type = parse_type();
    elem_type = type;
    if (token == T_LBRACKET) {
      next_token();
      rows = parse_const_expr();
      expect(T_RBRACKET, "expected ]\n");
      if (rows <= 0) die("array length must be positive\n");
      dims = 1;
      if (token == T_LBRACKET) {
        next_token();
        cols = parse_const_expr();
        expect(T_RBRACKET, "expected ]\n");
        if (cols <= 0) die("array length must be positive\n");
        dims = 2;
      }
      type = dims == 2 ? TY_ARRAY2_BASE + elem_type : TY_ARRAY_BASE + elem_type;
    }
  }
  if (dims > 0) {
    long total = rows * (cols ? cols : 1);
    long offset = reserve_data(storage_size(elem_type) * total);
    long j;
    for (j = 0; j < storage_size(elem_type) * total; j++) data[offset + j] = 0;
    if (token == T_EQUAL) {
      next_token();
      parse_array_initializer(elem_type, offset, rows, cols, dims);
    }
    expect(T_SEMI, "expected ;\n");
    if (existing >= 0) die("duplicate array global\n");
    if (global_count >= MAX_GLOBALS) die("too many globals\n");
    for (i = 0; i < length; i++) global_names[global_count][i] = name[i];
    global_lengths[global_count] = length;
    global_offsets[global_count] = offset;
    global_types[global_count] = type;
    global_tentative[global_count] = 0;
    global_cols[global_count] = cols;
    global_count++;
    return;
  }
  if (is_extern && token == T_SEMI) {
    next_token();
    if (existing < 0) {
      if (global_count >= MAX_GLOBALS) die("too many globals\n");
      long offset = reserve_data(8);
      write_u64_at(data, offset, 0);
      for (i = 0; i < length; i++) global_names[global_count][i] = name[i];
      global_lengths[global_count] = length;
      global_offsets[global_count] = offset;
      global_types[global_count] = type;
      global_tentative[global_count] = 1;
      global_count++;
    }
    return;
  }
  expect(T_EQUAL, "expected =\n");
  long value = parse_const_expr();
  expect(T_SEMI, "expected ;\n");
  long offset;
  if (existing >= 0) {
    offset = global_offsets[existing];
    global_types[existing] = type;
    global_tentative[existing] = 0;
  } else {
    if (global_count >= MAX_GLOBALS) die("too many globals\n");
    offset = reserve_data(8);
    for (i = 0; i < length; i++) global_names[global_count][i] = name[i];
    global_lengths[global_count] = length;
    global_offsets[global_count] = offset;
    global_types[global_count] = type;
    global_tentative[global_count] = 0;
    global_cols[global_count] = 0;
    global_count++;
  }
  write_u64_at(data, offset, (unsigned long)value);
}

static void gen_program(void) {
  scan_functions();
  heap_pointer_offset = reserve_data(8);
  free_head_offset = reserve_data(8);
  next_token();
  long entry = emit_jmp();
  int main_started = 0;
  long main_start = 0;
  while (token != T_EOF) {
    int is_extern = 0;
    if (token == T_STATIC || token == T_EXTERN) {
      is_extern = token == T_EXTERN;
      next_token();
    }
    if (token == T_CONST) {
      if (main_started) die("constants must precede statements\n");
      parse_const();
      continue;
    }
    if (token == T_GLOBAL) {
      if (main_started) die("globals must precede statements\n");
      parse_global(is_extern);
      continue;
    }
    if (token == T_STRUCT) {
      if (main_started) die("structs must precede statements\n");
      parse_struct();
      continue;
    }
    if (token == T_UNION) {
      if (main_started) die("unions must precede statements\n");
      parse_union();
      continue;
    }
    if (token == T_ENUM) {
      if (main_started) die("enums must precede statements\n");
      parse_enum();
      continue;
    }
    if (token == T_TYPEDEF) {
      if (main_started) die("typedefs must precede statements\n");
      parse_typedef();
      continue;
    }
    if (token == T_FN) {
      if (main_started) die("functions must precede statements\n");
      gen_function();
      continue;
    }
    if (!main_started) {
      main_started = 1;
      main_start = code_length;
      local_count = 0;
      max_local_count = 0;
      in_function = 0;
      emit_prologue();
    }
    gen_statement();
  }
  if (!main_started) {
    main_start = code_length;
    local_count = 0;
    max_local_count = 0;
    emit_prologue();
  }
  emit(0xc9);
  emit(0xb8);
  emit_u32(60);
  emit(0x31);
  emit(0xff);
  emit(0x0f);
  emit(0x05);
  patch_frame();
  patch_jump_to(entry, main_start);
  resolve_calls();
  resolve_labels();
  long base = 0x400000 + 120 + code_length;
  long i;
  for (i = 0; i < data_fixup_count; i++) {
    u32 value = (u32)(base + data_fixup_offsets[i]);
    long at = data_fixup_positions[i];
    code[at] = (u8)(value & 0xff);
    code[at + 1] = (u8)((value >> 8) & 0xff);
    code[at + 2] = (u8)((value >> 16) & 0xff);
    code[at + 3] = (u8)((value >> 24) & 0xff);
  }
  setup_heap();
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
  if (code_length + data_length + 120 > (long)sizeof(image))
    die("program too large\n");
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
  put_u32(h + 68, 7);
  put_u64(h + 72, 0, 0);
  put_u64(h + 80, 0x400000, 0);
  put_u64(h + 88, 0x400000, 0);
  put_u64(h + 96, (u32)image_filesz, 0);
  put_u64(h + 104, (u32)image_memsz, 0);
  put_u64(h + 112, 0x1000, 0);
  for (i = 0; i < code_length; i++) image[120 + i] = code[i];
  for (i = 0; i < data_length; i++) image[120 + code_length + i] = data[i];
  image_length = 120 + code_length + data_length;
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
