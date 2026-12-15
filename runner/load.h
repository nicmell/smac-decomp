/* Guest state and routines shared by runner/load.c and the lifted load path.
 * The lifted C declares the same objects through pcrecomp's recomp_types.h. */
#ifndef SMAC_LOAD_H
#define SMAC_LOAD_H

#include <stddef.h>
#include <stdint.h>

typedef void (*recomp_func_t)(void);

extern uint32_t g_eax, g_ecx, g_edx, g_esp, g_ebx, g_esi, g_edi, g_ebp;
extern uint32_t g_cur_func;
extern ptrdiff_t g_mem_base;
extern uint32_t g_icall_trace[128], g_icall_from[128];
extern uint32_t g_icall_trace_idx, g_icall_count;

recomp_func_t recomp_lookup(uint32_t va);
recomp_func_t recomp_lookup_manual(uint32_t va);
recomp_func_t recomp_lookup_import(uint32_t va);

/* Lifted. */
void sub_005A9760(void); /* load_daemon(path, 0) */
void sub_005C89B0(void); /* year of the Load Game popup, appended to a string */
void sub_00579840(void); /* is_known(x, y, faction) */
void sub_005BFE90(void); /* veh_at(x, y) */

/* Adapters. */
void sub_00634BB0(void); /* the game's open of a file in its directories */
void sub_00646855(void); /* fgetc */
void sub_00646178(void); /* fread */
void sub_00645598(void); /* fclose */
void sub_00645660(void); /* strcmp */
void sub_006468D0(void); /* strstr */
void sub_00646950(void); /* remove */
void sub_00645930(void); /* memcpy */
void sub_006465F0(void); /* memset */
void sub_00645460(void); /* strcpy */
void sub_00645470(void); /* strcat */
void sub_006453E0(void); /* strlen */
void sub_006470A6(void); /* malloc */
void sub_00644EF2(void); /* free */
void sub_00647132(void); /* realloc */
void sub_0064FC88(void); /* itoa */

/* Callees that stop the run. */
__attribute__((noreturn)) void sub_00470F70(void);
__attribute__((noreturn)) void sub_00538FB0(void);
__attribute__((noreturn)) void sub_005C5AE0(void);
__attribute__((noreturn)) void sub_0051E110(void);
__attribute__((noreturn)) void sub_0064603F(void);
__attribute__((noreturn)) void sub_00644DFF(void);
__attribute__((noreturn)) void sub_006262F0(void);

#endif
