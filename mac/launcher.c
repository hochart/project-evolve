/* The program macOS starts when someone opens the installer: hand over to the Python inside the app. */
#include <limits.h>
#include <mach-o/dyld.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

int main(int argc, char **argv) {
  char raw[PATH_MAX], here[PATH_MAX], python[PATH_MAX + 64], script[PATH_MAX + 64];
  uint32_t size = sizeof raw;
  if (_NSGetExecutablePath(raw, &size) || !realpath(raw, here)) return 1;
  for (int i = 0; i < 2; i++) *strrchr(here, '/') = 0; /* .../Contents */
  snprintf(python, sizeof python, "%s/Resources/python/bin/python3.13", here);
  snprintf(script, sizeof script, "%s/Resources/launch.py", here);
  char **args = calloc(argc + 5, sizeof *args);
  int n = 0;
  args[n++] = python;
  args[n++] = "-I";
  args[n++] = "-B";
  args[n++] = script;
  for (int i = 1; i < argc; i++) args[n++] = argv[i];
  execv(python, args);
  return 1;
}
