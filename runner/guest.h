/* Guest state shared by the runner and the lifted routines. The lifted C
 * declares the same objects through pcrecomp's recomp_types.h. */
#ifndef SMAC_GUEST_H
#define SMAC_GUEST_H

#include <stddef.h>
#include <stdint.h>

extern uint32_t g_eax, g_ecx, g_edx, g_esp, g_ebx, g_esi, g_edi, g_ebp;
extern uint32_t g_cur_func;
extern ptrdiff_t g_mem_base;

void sub_004F8090(void); /* vector_dist(dx, dy) */
void sub_005A5910(void); /* map distance(x1, y1, x2, y2) */

#endif
