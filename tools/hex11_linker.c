/* Freestanding hex11 linker: read concatenated SODSOBJ1 objects on stdin,
   resolve relocations, and write a flat image on stdout. */
typedef long i64;
typedef unsigned long u64;
typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned int u32;

#define MAX_INPUT (1u << 20)
#define MAX_OUTPUT (1u << 20)
#define MAX_OBJECTS 16
#define MAX_SYMBOLS 1024
#define MAX_RELOCS 4096
#define MAX_NAME 64

typedef struct {
  long text_start;
  long text_size;
  long base;
  long sym_start;
  long sym_count;
  long reloc_start;
  long reloc_count;
} Object;

static char input[MAX_INPUT];
static long input_length;
static u8 output[MAX_OUTPUT];
static long output_length;
static Object objects[MAX_OBJECTS];
static long object_count;
static char *sym_name[MAX_SYMBOLS];
static long sym_name_length[MAX_SYMBOLS];
static u32 sym_offset[MAX_SYMBOLS];
static u8 sym_flags[MAX_SYMBOLS];
static long sym_object[MAX_SYMBOLS];
static long symbol_count;
static u32 reloc_offset[MAX_RELOCS];
static long reloc_symbol[MAX_RELOCS];
static u8 reloc_kind[MAX_RELOCS];
static long reloc_object[MAX_RELOCS];
static long reloc_count;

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

static u8 read_byte(long at) {
  if (at < 0 || at >= input_length) die("truncated object\n");
  return (u8)input[at];
}

static u32 read_u16(long at) {
  return (u32)read_byte(at) | ((u32)read_byte(at + 1) << 8);
}

static u32 read_u32(long at) {
  return (u32)read_byte(at) | ((u32)read_byte(at + 1) << 8) |
         ((u32)read_byte(at + 2) << 16) | ((u32)read_byte(at + 3) << 24);
}

static void put_u32(long at, u32 value) {
  output[at] = (u8)(value & 0xff);
  output[at + 1] = (u8)((value >> 8) & 0xff);
  output[at + 2] = (u8)((value >> 16) & 0xff);
  output[at + 3] = (u8)((value >> 24) & 0xff);
}

static void put_u64(long at, u64 value) {
  long i;
  for (i = 0; i < 8; i++) output[at + i] = (u8)((value >> (8 * i)) & 0xff);
}

static int same_name(char *a, long a_length, char *b, long b_length) {
  if (a_length != b_length) return 0;
  long i;
  for (i = 0; i < a_length; i++)
    if (a[i] != b[i]) return 0;
  return 1;
}

static long find_global(char *name, long length) {
  long i;
  for (i = 0; i < symbol_count; i++) {
    if (!(sym_flags[i] & 2) || (sym_flags[i] & 1)) continue;
    if (same_name(name, length, sym_name[i], sym_name_length[i])) return i;
  }
  return -1;
}

static void parse_objects(void) {
  long offset = 0;
  while (offset < input_length) {
    if (object_count >= MAX_OBJECTS) die("too many objects\n");
    if (input_length - offset < 28) die("truncated object\n");
    const char *magic = "SODSOBJ1";
    long i;
    for (i = 0; i < 8; i++)
      if (input[offset + i] != magic[i]) die("bad object magic\n");
    u32 total = read_u32(offset + 8);
    u32 text_size = read_u32(offset + 12);
    u32 sym_count = read_u32(offset + 16);
    u32 reloc_count_in = read_u32(offset + 20);
    if (total < 28 || offset + total > input_length) die("bad object size\n");
    Object *object = &objects[object_count];
    object->text_start = offset + 28;
    object->text_size = text_size;
    object->sym_start = symbol_count;
    long p = offset + 28 + text_size;
    if (p > offset + total) die("truncated text\n");
    for (i = 0; i < (long)sym_count; i++) {
      if (symbol_count >= MAX_SYMBOLS) die("too many symbols\n");
      u32 name_length = read_u16(p);
      p += 2;
      if (name_length == 0 || name_length >= MAX_NAME) die("bad symbol name\n");
      if (p + (long)name_length + 5 > offset + total) die("truncated symbol\n");
      sym_name[symbol_count] = input + p;
      sym_name_length[symbol_count] = name_length;
      p += name_length;
      sym_offset[symbol_count] = read_u32(p);
      p += 4;
      sym_flags[symbol_count] = read_byte(p);
      p += 1;
      sym_object[symbol_count] = object_count;
      symbol_count++;
    }
    object->sym_count = symbol_count - object->sym_start;
    object->reloc_start = reloc_count;
    for (i = 0; i < (long)reloc_count_in; i++) {
      if (reloc_count >= MAX_RELOCS) die("too many relocations\n");
      if (p + 9 > offset + total) die("truncated relocation\n");
      u32 at = read_u32(p);
      u32 symbol = read_u32(p + 4);
      u8 kind = read_byte(p + 8);
      p += 9;
      if (symbol >= (u32)object->sym_count) die("bad symbol index\n");
      if (kind > 3) die("bad relocation kind\n");
      reloc_offset[reloc_count] = at;
      reloc_symbol[reloc_count] = object->sym_start + symbol;
      reloc_kind[reloc_count] = kind;
      reloc_object[reloc_count] = object_count;
      reloc_count++;
    }
    object->reloc_count = reloc_count - object->reloc_start;
    if (p != offset + total) die("object size mismatch\n");
    offset += total;
    object_count++;
  }
  if (object_count == 0) die("no objects\n");
}

static void layout(void) {
  long total = 0;
  long i;
  for (i = 0; i < object_count; i++) {
    objects[i].base = total;
    total += objects[i].text_size;
  }
  if (total > (long)sizeof(output)) die("linked image too large\n");
  output_length = total;
  for (i = 0; i < object_count; i++) {
    long j;
    for (j = 0; j < objects[i].text_size; j++)
      output[objects[i].base + j] = (u8)input[objects[i].text_start + j];
  }
}

static void check_duplicate_globals(void) {
  long i;
  for (i = 0; i < symbol_count; i++) {
    if (!(sym_flags[i] & 2) || (sym_flags[i] & 1)) continue;
    long j;
    for (j = 0; j < i; j++) {
      if (!(sym_flags[j] & 2) || (sym_flags[j] & 1)) continue;
      if (same_name(sym_name[i], sym_name_length[i], sym_name[j],
                    sym_name_length[j]))
        die("duplicate global\n");
    }
  }
}

static void relocate(void) {
  long i;
  for (i = 0; i < reloc_count; i++) {
    long symbol = reloc_symbol[i];
    if (sym_flags[symbol] & 1) {
      symbol = find_global(sym_name[symbol], sym_name_length[symbol]);
      if (symbol < 0) die("undefined external\n");
    }
    long symbol_object = sym_object[symbol];
    long place_object = reloc_object[i];
    long value = 0x400000 + objects[symbol_object].base + sym_offset[symbol];
    long place = 0x400000 + objects[place_object].base + reloc_offset[i];
    long at = objects[place_object].base + reloc_offset[i];
    switch (reloc_kind[i]) {
      case 0:
        if (reloc_offset[i] + 4 > objects[place_object].text_size)
          die("relocation out of range\n");
        put_u32(at, (u32)value);
        break;
      case 1:
        if (reloc_offset[i] + 8 > objects[place_object].text_size)
          die("relocation out of range\n");
        put_u64(at, (u64)value);
        break;
      case 2:
        if (reloc_offset[i] + 4 > objects[place_object].text_size)
          die("relocation out of range\n");
        put_u32(at, (u32)(value - (place + 4)));
        break;
      default:
        if (reloc_offset[i] + 1 > objects[place_object].text_size)
          die("relocation out of range\n");
        long displacement = value - (place + 1);
        if (displacement < -128 || displacement > 127)
          die("short relocation out of range\n");
        output[at] = (u8)displacement;
        break;
    }
  }
}

static void write_all(void) {
  long offset = 0;
  while (offset < output_length) {
    long count = sys3(1, 1, (i64)(output + offset), output_length - offset);
    if (count <= 0) die("write error\n");
    offset += count;
  }
}

void _start(void) {
  read_all();
  parse_objects();
  check_duplicate_globals();
  layout();
  relocate();
  write_all();
  sys3(60, 0, 0, 0);
  for (;;) {}
}
