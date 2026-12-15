/* Runs lifted Alien Crossfire routines over a CSV of results that the original
 * x86 code produced, and counts the cases that differ.
 *
 *   compare vector-dist  < vector-dist.csv
 *   compare map-distance < map-distance.csv
 *
 * The last line is "cases N mismatches M". Exit status: 0 when every case
 * matches, 1 on a mismatch, 2 on bad usage or input. */

#include <inttypes.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "guest.h"

uint32_t g_eax, g_ecx, g_edx, g_esp, g_ebx, g_esi, g_edi, g_ebp;
uint32_t g_cur_func;
ptrdiff_t g_mem_base;

/* One host block holds every guest address that the routines touch: the
 * stack below the image and the map globals in .data. */
#define GUEST_BASE 0x00300000u
#define GUEST_END 0x00A0C000u
#define STACK_TOP 0x00310000u
#define RETURN_ADDRESS 0xDEAD0000u
#define MAP_IS_FLAT 0x0094988Cu
#define MAP_HALF_WIDTH 0x0068FAF0u
#define MAP_WIDTH 0x00949870u

static const uint32_t preserved_ebx = 0x11111111u;
static const uint32_t preserved_ebp = 0x22222222u;
static const uint32_t preserved_esi = 0x33333333u;
static const uint32_t preserved_edi = 0x44444444u;

#define MAX_ARGUMENTS 4
#define MAX_REPORTED 10

static uint32_t *guest;

static void guest_write32(uint32_t address, uint32_t value) {
  if (address < GUEST_BASE || address >= GUEST_END || address % 4u != 0) {
    fprintf(stderr, "guest write outside the window: 0x%08" PRIX32 "\n",
            address);
    exit(2);
  }
  guest[(address - GUEST_BASE) / 4u] = value;
}

/* cdecl call: arguments right to left, then the return address. */
static int call_guest(void (*function)(void), const int32_t *arguments,
                      size_t count, int32_t *result) {
  uint32_t entry = STACK_TOP - 4u * (uint32_t)(count + 1u);
  for (size_t index = 0; index < count; index++) {
    guest_write32(entry + 4u * (uint32_t)(index + 1u),
                  (uint32_t)arguments[index]);
  }
  guest_write32(entry, RETURN_ADDRESS);
  g_esp = entry;
  g_eax = g_ecx = g_edx = 0;
  g_ebx = preserved_ebx;
  g_ebp = preserved_ebp;
  g_esi = preserved_esi;
  g_edi = preserved_edi;
  function();
  *result = (int32_t)g_eax;
  return g_esp == entry + 4u && g_ebx == preserved_ebx &&
         g_ebp == preserved_ebp && g_esi == preserved_esi &&
         g_edi == preserved_edi;
}

struct experiment {
  const char *name;
  const char *header;
  size_t inputs;    /* CSV columns before the result */
  size_t arguments; /* stack arguments of the routine */
  int sets_map;     /* the first two columns are map width and flatness */
  void (*function)(void);
};

static const struct experiment experiments[] = {
    {"vector-dist", "dx,dy,result", 2, 2, 0, sub_004F8090},
    {"map-distance", "width,flat,x1,y1,x2,y2,result", 6, 4, 1, sub_005A5910},
};

/* Reads count comma-separated integers that end the line, before LF or CRLF. */
static int parse_row(const char *line, int32_t *values, size_t count) {
  const char *cursor = line;
  for (size_t index = 0; index < count; index++) {
    if (index > 0) {
      if (*cursor != ',') {
        return 0;
      }
      cursor++;
    }
    char *end = NULL;
    long value = strtol(cursor, &end, 10);
    if (end == cursor || value < INT32_MIN || value > INT32_MAX) {
      return 0;
    }
    values[index] = (int32_t)value;
    cursor = end;
  }
  return strcmp(cursor, "\n") == 0 || strcmp(cursor, "\r\n") == 0;
}

/* Sets the map globals from the row and returns the four tile coordinates. */
static void prepare_map(const int32_t *row, int32_t *arguments) {
  guest_write32(MAP_WIDTH, (uint32_t)row[0]);
  guest_write32(MAP_HALF_WIDTH, (uint32_t)(row[0] / 2));
  guest_write32(MAP_IS_FLAT, (uint32_t)row[1]);
  memcpy(arguments, row + 2, 4 * sizeof *arguments);
}

int main(int argc, char **argv) {
  const struct experiment *chosen = NULL;
  for (size_t index = 0; argc == 2 && index < 2; index++) {
    if (strcmp(argv[1], experiments[index].name) == 0) {
      chosen = &experiments[index];
    }
  }
  if (chosen == NULL) {
    fprintf(stderr, "usage: compare vector-dist|map-distance < cases.csv\n");
    return 2;
  }
  guest = (uint32_t *)calloc((GUEST_END - GUEST_BASE) / 4u, sizeof *guest);
  if (guest == NULL) {
    fprintf(stderr, "out of memory\n");
    return 2;
  }
  g_mem_base = (ptrdiff_t)(uintptr_t)guest - (ptrdiff_t)GUEST_BASE;

  char line[128];
  if (fgets(line, sizeof line, stdin) == NULL ||
      strcspn(line, "\r\n") != strlen(chosen->header) ||
      strncmp(line, chosen->header, strlen(chosen->header)) != 0) {
    fprintf(stderr, "expected the header %s\n", chosen->header);
    return 2;
  }

  unsigned long cases = 0;
  unsigned long mismatches = 0;
  while (fgets(line, sizeof line, stdin) != NULL) {
    int32_t row[MAX_ARGUMENTS + 3];
    int32_t arguments[MAX_ARGUMENTS];
    int32_t result = 0;
    if (!parse_row(line, row, chosen->inputs + 1u)) {
      fprintf(stderr, "bad row %lu: %s", cases + 1u, line);
      return 2;
    }
    if (chosen->sets_map) {
      prepare_map(row, arguments);
    } else {
      memcpy(arguments, row, chosen->arguments * sizeof *arguments);
    }
    int clean =
        call_guest(chosen->function, arguments, chosen->arguments, &result);
    int32_t expected = row[chosen->inputs];
    cases++;
    if (!clean || result != expected) {
      if (++mismatches <= MAX_REPORTED) {
        printf("mismatch row %lu expected %" PRId32 " actual %" PRId32
               " registers %s\n",
               cases, expected, result, clean ? "kept" : "changed");
      }
    }
  }
  if (ferror(stdin)) {
    fprintf(stderr, "read error after row %lu\n", cases);
    return 2;
  }
  printf("cases %lu mismatches %lu\n", cases, mismatches);
  free(guest);
  return mismatches == 0 ? 0 : 1;
}
