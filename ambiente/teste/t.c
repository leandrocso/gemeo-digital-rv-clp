int nondet_int(void);
int main(void){ int x = nondet_int(); __ESBMC_assume(x >= 0 && x < 10); __ESBMC_assert(x < 10, "x<10"); double d = 1.5; __ESBMC_assert(d + d == 3.0, "fp"); return 0; }
