
#include <stdint.h>
#include "cfu_sequences.h"
static volatile uint32_t failures, checks;
void initialise_benchmark(void) { failures=0; checks=0; }
void warm_caches(int heat) { (void)heat; }
static void check(uint32_t got, uint32_t expected) { checks++; if(got!=expected) failures++; }
int benchmark(void) {
  // Missing preparation and repeat execute must fail without hanging.
  check(isaac_cfu_seq_ADD_XOR3_execute(1), ISAAC_CFU_SEQUENCE_ERROR);
  isaac_cfu_seq_ADD_XOR3_prepare(1,2);
  check(isaac_cfu_seq_ADD_XOR3_execute(3),0);
  check(isaac_cfu_seq_ADD_XOR3_execute(3),ISAAC_CFU_SEQUENCE_ERROR);
  // An operation-tag mismatch consumes the overwritten slot.
  isaac_cfu_seq_ADD_XOR3_prepare(1,2);
  isaac_cfu_seq_XOR_ADD_MUL4_prepare(3,4);
  check(isaac_cfu_seq_ADD_XOR3_execute(5),ISAAC_CFU_SEQUENCE_ERROR);
  check(isaac_cfu_seq_XOR_ADD_MUL4_execute(5,6),ISAAC_CFU_SEQUENCE_ERROR);
  // Most recent preparation wins, including for the same operation.
  isaac_cfu_seq_ADD_XOR3_prepare(1,2);
  isaac_cfu_seq_ADD_XOR3_prepare(7,8);
  check(isaac_cfu_seq_ADD_XOR3_execute(9),6);
  uint32_t state=0x87654321u;
  for(uint32_t i=0;i<128;i++) {
    state=state*1664525u+1013904223u; uint32_t a=state;
    state=state*1664525u+1013904223u; uint32_t b=state;
    state=state*1664525u+1013904223u; uint32_t c=state;
    state=state*1664525u+1013904223u; uint32_t d=state;
    check(isaac_cfu_seq_ADD_XOR3(a,b,c),(a+b)^c);
    check(isaac_cfu_seq_XOR_ADD_MUL4(a,b,c,d),((a^b)+c)*d);
    // Separate prepare and execute with intervening ordinary instructions.
    isaac_cfu_seq_ADD_XOR3_prepare(a,b);
    __asm__ volatile("nop\n\tnop\n\tnop" ::: "memory");
    check(isaac_cfu_seq_ADD_XOR3_execute(c),(a+b)^c);
  }
  return (int)failures;
}
int verify_benchmark(int result) { return result==0 && failures==0 && checks==390; }
