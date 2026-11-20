#include <stddef.h>
#include <stdint.h>
#include "cfu_soc.h"
void *memset(void *p, int value, size_t n) {
  volatile unsigned char *dst=p; for(size_t i=0;i<n;i++) dst[i]=(unsigned char)value; return p;
}
void *memcpy(void *p, const void *q, size_t n) {
  volatile unsigned char *dst=p; const volatile unsigned char *src=q;
  for(size_t i=0;i<n;i++) dst[i]=src[i]; return p;
}
__attribute__((noreturn)) void exit(int status) {
  (void)status; const char *msg="ISAAC_CFU_BENCH_FAIL\n";
  while(*msg) { while(*(volatile uint32_t *)CFU_UART_TXFULL) {} *(volatile uint32_t *)CFU_UART_RXTX=*msg++; }
  while(!*(volatile uint32_t *)CFU_UART_TXEMPTY) {}
  *(volatile uint32_t *)CFU_SIM_FINISH=1; for(;;) {}
}
