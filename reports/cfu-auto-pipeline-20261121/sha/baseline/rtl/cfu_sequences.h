// Generated experimental single-context CFU sequences.
// Interrupt handlers and other contexts must not use this CFU.
#ifndef ISAAC_CFU_SEQUENCES_H
#define ISAAC_CFU_SEQUENCES_H
#include <stdint.h>
#define ISAAC_CFU_SEQUENCE_ERROR UINT32_C(0xbad0cf00)
#define isaac_cfu_seq_SHA_CH3_PREPARE_ID 0
#define isaac_cfu_seq_SHA_CH3_EXECUTE_ID 1
static inline void isaac_cfu_seq_SHA_CH3_prepare(uint32_t a, uint32_t b) {
  __asm__ volatile(".insn r 0x0b, 0, 0, x0, %0, %1" : : "r"(a), "r"(b) : "memory");
}
static inline uint32_t isaac_cfu_seq_SHA_CH3_execute(uint32_t c) {
  uint32_t result;
  __asm__ volatile(".insn r 0x0b, 1, 0, %0, %1, x0"
      : "=r"(result) : "r"(c) : "memory");
  return result;
}
static inline uint32_t isaac_cfu_seq_SHA_CH3(uint32_t a, uint32_t b, uint32_t c) {
  uint32_t result;
  __asm__ volatile(".insn r 0x0b, 0, 0, x0, %1, %2\n\t"
                   ".insn r 0x0b, 1, 0, %0, %3, x0"
      : "=&r"(result) : "r"(a), "r"(b), "r"(c) : "memory");
  return result;
}
#define isaac_cfu_seq_SHA_MAJ3_PREPARE_ID 2
#define isaac_cfu_seq_SHA_MAJ3_EXECUTE_ID 3
static inline void isaac_cfu_seq_SHA_MAJ3_prepare(uint32_t a, uint32_t b) {
  __asm__ volatile(".insn r 0x0b, 2, 0, x0, %0, %1" : : "r"(a), "r"(b) : "memory");
}
static inline uint32_t isaac_cfu_seq_SHA_MAJ3_execute(uint32_t c) {
  uint32_t result;
  __asm__ volatile(".insn r 0x0b, 3, 0, %0, %1, x0"
      : "=r"(result) : "r"(c) : "memory");
  return result;
}
static inline uint32_t isaac_cfu_seq_SHA_MAJ3(uint32_t a, uint32_t b, uint32_t c) {
  uint32_t result;
  __asm__ volatile(".insn r 0x0b, 2, 0, x0, %1, %2\n\t"
                   ".insn r 0x0b, 3, 0, %0, %3, x0"
      : "=&r"(result) : "r"(a), "r"(b), "r"(c) : "memory");
  return result;
}
#define isaac_cfu_seq_SHA_ROUND4_PREPARE_ID 4
#define isaac_cfu_seq_SHA_ROUND4_EXECUTE_ID 5
static inline void isaac_cfu_seq_SHA_ROUND4_prepare(uint32_t a, uint32_t b) {
  __asm__ volatile(".insn r 0x0b, 4, 0, x0, %0, %1" : : "r"(a), "r"(b) : "memory");
}
static inline uint32_t isaac_cfu_seq_SHA_ROUND4_execute(uint32_t c, uint32_t d) {
  uint32_t result;
  __asm__ volatile(".insn r 0x0b, 5, 0, %0, %1, %2"
      : "=r"(result) : "r"(c), "r"(d) : "memory");
  return result;
}
static inline uint32_t isaac_cfu_seq_SHA_ROUND4(uint32_t a, uint32_t b, uint32_t c, uint32_t d) {
  uint32_t result;
  __asm__ volatile(".insn r 0x0b, 4, 0, x0, %1, %2\n\t"
                   ".insn r 0x0b, 5, 0, %0, %3, %4"
      : "=&r"(result) : "r"(a), "r"(b), "r"(c), "r"(d) : "memory");
  return result;
}
#endif
