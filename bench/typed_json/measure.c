/* Tiny POSIX supervisor: the measured child inherits this program's small RSS,
 * not the Python controller's input fixture, compiler metadata or captured output. */
#define _GNU_SOURCE
#include <errno.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <sys/resource.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>

static volatile sig_atomic_t child_pid = 0;
static volatile sig_atomic_t timed_out = 0;
static void expire(int sig) {
    (void)sig;
    timed_out = 1;
    if (child_pid > 0) {
        kill(-(pid_t)child_pid, SIGKILL);
        kill((pid_t)child_pid, SIGKILL);
    }
}
static double seconds(struct timespec t) { return t.tv_sec + t.tv_nsec / 1e9; }
static double cpu_seconds(struct timeval t) { return t.tv_sec + t.tv_usec / 1e6; }

int main(int argc, char **argv) {
    if (argc < 4) return 125;
    struct timespec start, end;
    struct rusage usage = {0};
    struct sigaction action = {0};
    action.sa_handler = expire;
    sigemptyset(&action.sa_mask);
    sigaction(SIGALRM, &action, NULL);
    clock_gettime(CLOCK_MONOTONIC, &start);
    pid_t pid = fork();
    if (pid < 0) return 125;
    if (pid == 0) {
        setsid();
        execvp(argv[3], argv + 3);
        perror("execvp");
        _exit(127);
    }
    child_pid = pid;
    alarm((unsigned)atoi(argv[2]));
    int status = 0;
    while (wait4(pid, &status, 0, &usage) < 0) {
        if (errno != EINTR) return 125;
    }
    alarm(0);
    clock_gettime(CLOCK_MONOTONIC, &end);
    int sig = WIFSIGNALED(status) ? WTERMSIG(status) : 0;
    int code = WIFEXITED(status) ? WEXITSTATUS(status) : 128 + sig;
    FILE *out = fopen(argv[1], "w");
    if (!out) return 125;
    fprintf(out, "{\"elapsed_s\":%.9f,\"user_s\":%.9f,\"system_s\":%.9f,\"max_rss_native\":%ld,\"exit_code\":%d,\"signal\":%d,\"timed_out\":%s}\n",
            seconds(end) - seconds(start), cpu_seconds(usage.ru_utime),
            cpu_seconds(usage.ru_stime), usage.ru_maxrss, code, sig,
            timed_out ? "true" : "false");
    if (fclose(out) != 0) return 125;
    return code;
}
