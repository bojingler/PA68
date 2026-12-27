/* fakenvml.c - (V9a) a stand-in for the management library that lies beside libcuda under WSL, where libcuda's own file names no release: it
   answers the driver's release and nothing else (tests/tools/vecdriver-check.py) */
#include <stdio.h>
int nvmlInit_v2(void) { return 0; }
int nvmlShutdown(void) { return 0; }
int nvmlSystemGetDriverVersion(char *v, unsigned n) { return snprintf(v, n, "620.99.01") < (int)n ? 0 : 7; }
