/*
 * Freestanding x86_64 init for the SODS boot image.
 *
 * It prints the boot banners, reads `enabled|name|restart|command` lines from
 * /etc/sods/services, and runs each enabled command with /bin/sh -c.  Raw
 * syscalls keep it libc-free, so the source-built gcc-12 can produce it with
 * -nostdlib.  Restart policy and dependencies remain the shell init's job.
 */

typedef unsigned long size_t;

static long syscall1(long number, long a) {
  long result;
  __asm__ volatile("syscall"
                   : "=a"(result)
                   : "a"(number), "D"(a)
                   : "rcx", "r11", "memory");
  return result;
}

static long syscall2(long number, long a, long b) {
  long result;
  __asm__ volatile("syscall"
                   : "=a"(result)
                   : "a"(number), "D"(a), "S"(b)
                   : "rcx", "r11", "memory");
  return result;
}

static long syscall3(long number, long a, long b, long c) {
  long result;
  __asm__ volatile("syscall"
                   : "=a"(result)
                   : "a"(number), "D"(a), "S"(b), "d"(c)
                   : "rcx", "r11", "memory");
  return result;
}

static long syscall4(long number, long a, long b, long c, long d) {
  long result;
  register long r10 __asm__("r10") = d;
  __asm__ volatile("syscall"
                   : "=a"(result)
                   : "a"(number), "D"(a), "S"(b), "d"(c), "r"(r10)
                   : "rcx", "r11", "memory");
  return result;
}

static long sys_write(long fd, const void *buffer, size_t length) {
  return syscall3(1, fd, (long)buffer, (long)length);
}

static long sys_read(long fd, void *buffer, size_t length) {
  return syscall3(0, fd, (long)buffer, (long)length);
}

static long sys_open(const char *path, long flags) {
  return syscall3(2, (long)path, flags, 0);
}

static long sys_close(long fd) { return syscall1(3, fd); }

static long sys_fork(void) { return syscall1(57, 0); }

static long sys_execve(const char *path, char *const argv[], char *const envp[]) {
  return syscall3(59, (long)path, (long)argv, (long)envp);
}

static long sys_wait4(long pid) { return syscall4(61, pid, 0, 0, 0); }

static long sys_pause(void) { return syscall1(34, 0); }

struct timespec {
  long seconds;
  long nanoseconds;
};

static void sleep_one(void) {
  struct timespec delay = {1, 0};
  syscall2(35, (long)&delay, 0);
}

static void sys_exit(long status) {
  __asm__ volatile("syscall" : : "a"(60L), "D"(status) : "rcx", "r11", "memory");
  for (;;) sys_pause();
}

static void run_command(char *command) {
  static char *envp[] = {"PATH=/bin", "LD_LIBRARY_PATH=/usr/lib:/usr/lib64", 0};
  char *argv[] = {"/bin/sh", "-c", command, 0};
  long pid = sys_fork();
  if (pid == 0) {
    sys_execve("/bin/sh", argv, envp);
    sys_exit(127);
  }
  if (pid > 0) sys_wait4(pid);
}

static void run_services(void) {
  static char buffer[4096];
  long descriptor = sys_open("/etc/sods/services", 0);
  if (descriptor < 0) return;
  long length = sys_read(descriptor, buffer, sizeof(buffer) - 1);
  sys_close(descriptor);
  if (length <= 0) return;
  buffer[length] = 0;
  long start = 0;
  for (long index = 0; index <= length; index++) {
    if (index != length && buffer[index] != '\n') continue;
    buffer[index] = 0;
    char *line = buffer + start;
    start = index + 1;
    if (line[0] != '1') continue;
    char *command = 0;
    char *restart = 0;
    int bars = 0;
    for (char *cursor = line; *cursor != 0; cursor++) {
      if (*cursor != '|') continue;
      *cursor = 0;
      bars++;
      if (bars == 2) restart = cursor + 1;
      if (bars == 3) {
        command = cursor + 1;
        break;
      }
    }
    if (bars == 2) {
      command = restart;
      restart = 0;
    }
    if (bars < 2 || command == 0 || command[0] == 0) continue;
    if (restart != 0 && restart[0] == '1') {
      long supervisor = sys_fork();
      if (supervisor == 0) {
        for (;;) {
          run_command(command);
          sleep_one();
        }
      }
    } else {
      run_command(command);
    }
  }
}

static const char banner[] = "SODS_BOOT_OK\nSODS_C_INIT\n";
static const char done[] = "SODS_C_SERVICES_DONE\n";

__attribute__((used, noinline)) static void init_main(void) {
  sys_write(1, banner, sizeof(banner) - 1);
  run_services();
  sys_write(1, done, sizeof(done) - 1);
  for (;;) sys_pause();
}

__attribute__((naked, noreturn)) void _start(void) {
  __asm__ volatile(
    "xor %ebp, %ebp\n"
    "andq $-16, %rsp\n"
    "call init_main\n"
  );
}
