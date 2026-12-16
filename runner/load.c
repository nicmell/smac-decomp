/* Loads an external Alien Crossfire save through the lifted load_daemon and
 * prints the fields that the Load Game popup shows.
 *
 *   load GUEST_MEMORY [X Y]... < SAVE
 *   load GUEST_MEMORY --map-csv < SAVE
 *
 * GUEST_MEMORY is the guest from the image base to the heap, as
 * smac_port.saveload.guest_memory builds it. The report has the format of
 * smac_port.saveload.report_lines, then the year line of the popup. With
 * --map-csv, stdout is only the map CSV that README.md describes. The C
 * runtime calls of the load path are adapters with the contract of the x86
 * oracle in saveload.py. Exit status: 0 with a report or a map, 2 on bad
 * usage or input or a map that cannot be scanned, 3 when the guest leaves the
 * load path or, with --map-csv, when a guest call returns dirty. */

#include <errno.h>
#include <inttypes.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "load.h"

uint32_t g_eax, g_ecx, g_edx, g_esp, g_ebx, g_esi, g_edi, g_ebp;
uint32_t g_cur_func;
ptrdiff_t g_mem_base;
uint32_t g_icall_trace[128], g_icall_from[128];
uint32_t g_icall_trace_idx, g_icall_count;

#define IMAGE_BASE 0x00400000u
#define STACK_BASE 0x00300000u
#define STACK_TOP 0x003F0000u
#define RUNTIME_BASE 0x00A0C000u
#define PATH_ADDRESS RUNTIME_BASE
#define FILE_ADDRESS (RUNTIME_BASE + 0x100u)
#define YEAR_BUFFER (RUNTIME_BASE + 0x300u)
#define HEAP_BASE 0x00B00000u
#define HEAP_END 0x02B00000u
#define RETURN_ADDRESS 0xDEAD0000u
#define BLOCK_HEADER 16u

#define TURN 0x009A64D4u
#define MISSION_YEAR 0x009A64D8u
#define STARTING_YEAR 0x0094B4D0u
#define DIFFICULTY 0x009A64C4u
#define PLAYER 0x00939284u
#define PLAYERS 0x00946A50u
#define PLAYER_SIZE 1436u
#define PLAYER_COUNT 8
#define VEHICLE_ERROR_SHOWN 0x009B228Cu
#define MAP_LIMIT 512
#define MAP_WIDTH 0x00949870u
#define MAP_HEIGHT 0x00949874u
#define UNITS 0x00952828u
#define UNIT_SIZE 52u
#define UNIT_LIMIT 2048
#define UNIT_COUNT 0x009A64C8u
#define BASES 0x0097D040u
#define BASE_SIZE 308u
#define BASE_LIMIT 512
#define BASE_COUNT 0x009A64CCu
#define NAME_LENGTH 24u
#define YEAR_LENGTH 16u

#define USAGE 2
#define FATAL 3

static const uint32_t preserved_ebx = 0x11111111u;
static const uint32_t preserved_ebp = 0x22222222u;
static const uint32_t preserved_esi = 0x33333333u;
static const uint32_t preserved_edi = 0x44444444u;

static uint8_t *window;

static struct {
  uint8_t *data;
  size_t size;
  size_t position;
  int open;
} save;

static uint32_t heap_top = HEAP_BASE;
static unsigned refused_removes;

__attribute__((noreturn)) static void fatal(const char *message,
                                            uint32_t value) {
  fprintf(stderr, "%s 0x%08" PRIX32 "\n", message, value);
  exit(FATAL);
}

/* Host address of guest [address, address + length), inside the window. */
static uint8_t *guest(uint32_t address, uint64_t length) {
  if (address < STACK_BASE || (uint64_t)address + length > HEAP_END) {
    fatal("guest access outside the window at", address);
  }
  return window + (address - STACK_BASE);
}

static uint32_t read32(uint32_t address) {
  uint32_t value;
  memcpy(&value, guest(address, 4), 4);
  return value;
}

static void write32(uint32_t address, uint32_t value) {
  memcpy(guest(address, 4), &value, 4);
}

static const char *string(uint32_t address) {
  const uint8_t *start = guest(address, 1);
  const void *end = memchr(start, 0, HEAP_END - address);
  if (end == NULL) {
    fatal("unterminated guest string at", address);
  }
  return (const char *)start;
}

/* Adapter entry: the return address at esp, then the cdecl arguments. */
static uint32_t argument(unsigned index) {
  return read32(g_esp + 4u + 4u * index);
}

static void adapter_return(uint32_t value) {
  g_eax = value;
  g_esp += 4u;
}

static void check_stream(uint32_t stream) {
  if (stream != FILE_ADDRESS || !save.open) {
    fatal("stream is not the open save:", stream);
  }
}

static uint32_t allocate(uint32_t size) {
  uint64_t block = (uint64_t)heap_top + BLOCK_HEADER;
  uint64_t top =
      (block + size + BLOCK_HEADER - 1u) & ~(uint64_t)(BLOCK_HEADER - 1u);
  if (top > HEAP_END) {
    return 0;
  }
  write32(heap_top, size);
  heap_top = (uint32_t)top;
  return (uint32_t)block;
}

static void check_block(uint32_t block) {
  if (block < HEAP_BASE + BLOCK_HEADER || block >= heap_top) {
    fatal("free or realloc of a block outside the heap:", block);
  }
}

void sub_00634BB0(void) {
  if (strcmp(string(argument(1)), "rb") != 0 || save.open) {
    fatal("open_game_file: only one open for reading, path", argument(0));
  }
  save.open = 1;
  adapter_return(FILE_ADDRESS);
}

void sub_00646855(void) {
  check_stream(argument(0));
  if (save.position >= save.size) {
    adapter_return(UINT32_MAX);
    return;
  }
  adapter_return(save.data[save.position++]);
}

void sub_00646178(void) {
  uint32_t buffer = argument(0);
  uint32_t size = argument(1);
  uint32_t count = argument(2);
  check_stream(argument(3));
  if (size == 0 || count == 0) {
    adapter_return(0);
    return;
  }
  uint64_t length = (uint64_t)size * count;
  if (length > save.size - save.position) {
    length = save.size - save.position;
  }
  memcpy(guest(buffer, length), save.data + save.position, (size_t)length);
  save.position += (size_t)length;
  adapter_return((uint32_t)(length / size));
}

void sub_00645598(void) {
  check_stream(argument(0));
  save.open = 0;
  adapter_return(0);
}

void sub_00645660(void) {
  int order = strcmp(string(argument(0)), string(argument(1)));
  adapter_return(order < 0 ? UINT32_MAX : order > 0 ? 1u : 0u);
}

void sub_006468D0(void) {
  const char *haystack = string(argument(0));
  const char *found = strstr(haystack, string(argument(1)));
  adapter_return(found == NULL ? 0u
                               : argument(0) + (uint32_t)(found - haystack));
}

/* The original deletes an iron-man save after its load; here it never deletes
 * a host file. */
void sub_00646950(void) {
  refused_removes++;
  adapter_return(UINT32_MAX);
}

void sub_00645930(void) {
  uint32_t length = argument(2);
  memmove(guest(argument(0), length), guest(argument(1), length), length);
  adapter_return(argument(0));
}

void sub_006465F0(void) {
  uint32_t length = argument(2);
  memset(guest(argument(0), length), (int)(argument(1) & 0xFFu), length);
  adapter_return(argument(0));
}

void sub_00645460(void) {
  const char *source = string(argument(1));
  size_t length = strlen(source) + 1u;
  memmove(guest(argument(0), length), source, length);
  adapter_return(argument(0));
}

void sub_00645470(void) {
  uint32_t end = argument(0) + (uint32_t)strlen(string(argument(0)));
  const char *source = string(argument(1));
  size_t length = strlen(source) + 1u;
  memmove(guest(end, length), source, length);
  adapter_return(argument(0));
}

void sub_006453E0(void) {
  adapter_return((uint32_t)strlen(string(argument(0))));
}

void sub_006470A6(void) { adapter_return(allocate(argument(0))); }

void sub_00644EF2(void) {
  if (argument(0) != 0) {
    check_block(argument(0));
  }
  adapter_return(0);
}

void sub_00647132(void) {
  uint32_t block = argument(0);
  uint32_t size = argument(1);
  if (block == 0) {
    adapter_return(allocate(size));
    return;
  }
  check_block(block);
  if (size == 0) {
    adapter_return(0);
    return;
  }
  uint32_t old = read32(block - BLOCK_HEADER);
  uint32_t moved = allocate(size);
  if (moved != 0) {
    uint32_t kept = old < size ? old : size;
    memmove(guest(moved, kept), guest(block, kept), kept);
  }
  adapter_return(moved);
}

void sub_0064FC88(void) {
  if (argument(2) != 10) {
    fatal("itoa with radix", argument(2));
  }
  char text[16];
  int length = snprintf(text, sizeof text, "%" PRId32, (int32_t)argument(0));
  memcpy(guest(argument(1), (uint32_t)length + 1u), text, (size_t)length + 1u);
  adapter_return(argument(1));
}

__attribute__((noreturn)) static void unreached(const char *what) {
  fprintf(stderr, "called %s at 0x%08" PRIX32 "\n", what, g_cur_func);
  exit(FATAL);
}

void sub_00470F70(void) { unreached("the redraw of a window"); }
void sub_00538FB0(void) { unreached("the seed of an iron-man save"); }
void sub_005C5AE0(void) { unreached("the display after a load"); }
void sub_0051E110(void) { unreached("the setup of several human players"); }
void sub_0064603F(void) { unreached("fwrite"); }
void sub_00644DFF(void) { unreached("exit"); }
void sub_006262F0(void) { unreached("the log of a vehicle bit error"); }

recomp_func_t recomp_lookup(uint32_t va) {
  fatal("unresolved indirect call to", va);
  return NULL;
}

recomp_func_t recomp_lookup_manual(uint32_t va) { return recomp_lookup(va); }

recomp_func_t recomp_lookup_import(uint32_t va) { return recomp_lookup(va); }

/* cdecl call from the host: arguments, then the return address. */
static int call_guest(void (*function)(void), const uint32_t *arguments,
                      unsigned count, uint32_t *result) {
  uint32_t entry = STACK_TOP - 4u * (count + 1u);
  write32(entry, RETURN_ADDRESS);
  for (unsigned index = 0; index < count; index++) {
    write32(entry + 4u * (index + 1u), arguments[index]);
  }
  g_esp = entry;
  g_eax = g_ecx = g_edx = 0;
  g_ebx = preserved_ebx;
  g_ebp = preserved_ebp;
  g_esi = preserved_esi;
  g_edi = preserved_edi;
  function();
  *result = g_eax;
  return g_esp == entry + 4u && g_ebx == preserved_ebx &&
         g_ebp == preserved_ebp && g_esi == preserved_esi &&
         g_edi == preserved_edi;
}

/* FNV-1a over the little-endian 64-bit words of guest [start, end). */
static uint64_t digest(uint32_t start, uint32_t end) {
  uint64_t value = 0xCBF29CE484222325u;
  for (uint32_t address = start; address < end; address += 8u) {
    uint64_t word;
    memcpy(&word, guest(address, 8), 8);
    value = (value ^ word) * 0x100000001B3u;
  }
  return value;
}

/* Up to the first NUL, with backslash and bytes outside 0x20-0x7E as \xHH. */
static void print_text(const char *name, uint32_t address, uint32_t length) {
  const uint8_t *text = guest(address, length);
  printf("%s ", name);
  for (uint32_t index = 0; index < length && text[index] != 0; index++) {
    uint8_t byte = text[index];
    if (byte >= 0x20u && byte < 0x7Fu && byte != '\\') {
      putchar(byte);
    } else {
      printf("\\x%02X", byte);
    }
  }
  putchar('\n');
}

static int16_t read16(uint32_t address) {
  int16_t value;
  memcpy(&value, guest(address, 2), 2);
  return value;
}

/* Lines of smac_port.saveload.map_summary. */
static void print_map_summary(int32_t player) {
  printf("map %" PRId32 "x%" PRId32 "\n", (int32_t)read32(MAP_WIDTH),
         (int32_t)read32(MAP_HEIGHT));
  int32_t bases = (int32_t)read32(BASE_COUNT);
  if (bases < 0 || bases > BASE_LIMIT) {
    printf("bases invalid count %" PRId32 "\n", bases);
  } else {
    int32_t own = 0;
    for (uint32_t index = 0; index < (uint32_t)bases; index++) {
      own += *guest(BASES + BASE_SIZE * index + 4u, 1) == player;
    }
    printf("own-bases %" PRId32 " of %" PRId32 ":", own, bases);
    for (uint32_t index = 0; index < (uint32_t)bases; index++) {
      uint32_t record = BASES + BASE_SIZE * index;
      if (*guest(record + 4u, 1) == player) {
        printf(" %" PRIu32 "(%d,%d)", index, read16(record),
               read16(record + 2u));
      }
    }
    putchar('\n');
  }
  int32_t units = (int32_t)read32(UNIT_COUNT);
  if (units < 0 || units > UNIT_LIMIT) {
    printf("units invalid count %" PRId32 "\n", units);
  } else {
    int32_t own = 0;
    for (uint32_t index = 0; index < (uint32_t)units; index++) {
      own += *guest(UNITS + UNIT_SIZE * index + 14u, 1) == player;
    }
    printf("own-units %" PRId32 " of %" PRId32 ":", own, units);
    for (uint32_t index = 0; index < (uint32_t)units; index++) {
      uint32_t record = UNITS + UNIT_SIZE * index;
      if (*guest(record + 14u, 1) == player) {
        printf(" %" PRIu32 "(%d,%d)p%d", index, read16(record),
               read16(record + 2u), read16(record + 10u));
      }
    }
    putchar('\n');
  }
}

/* 1 when is_known and veh_at can run on every tile of the loaded map. */
static int map_scannable(int32_t width, int32_t height) {
  return width > 0 && width <= MAP_LIMIT && height > 0 && height <= MAP_LIMIT &&
         read32(VEHICLE_ERROR_SHOWN) == 0;
}

/* Lines of smac_port.saveload.LoadMachine.selection: the original is_known and
 * veh_at on every tile, then on the tiles of the command line. */
static void print_selection(int32_t player, const long *tiles, size_t count) {
  int32_t width = (int32_t)read32(MAP_WIDTH);
  int32_t height = (int32_t)read32(MAP_HEIGHT);
  if (!map_scannable(width, height)) {
    printf("selection refused\n");
    return;
  }
  uint32_t known = 0;
  uint32_t total = 0;
  for (int32_t y = 0; y < height; y++) {
    for (int32_t x = y % 2; x < width; x += 2) {
      uint32_t arguments[3] = {(uint32_t)x, (uint32_t)y, (uint32_t)player};
      uint32_t result = 0;
      if (!call_guest(sub_00579840, arguments, 3, &result)) {
        fatal("is_known returned dirty at row", (uint32_t)y);
      }
      known += result != 0;
      total++;
    }
  }
  printf("known-tiles %" PRIu32 " of %" PRIu32 "\n", known, total);
  for (size_t index = 0; index + 1u < count; index += 2u) {
    long x = tiles[index];
    long y = tiles[index + 1u];
    if (x < 0 || x >= width || y < 0 || y >= height || (x + y) % 2 != 0) {
      printf("tile %ld,%ld invalid\n", x, y);
      continue;
    }
    uint32_t arguments[3] = {(uint32_t)x, (uint32_t)y, (uint32_t)player};
    uint32_t is_known = 0;
    uint32_t vehicle = 0;
    if (!call_guest(sub_00579840, arguments, 3, &is_known) ||
        !call_guest(sub_005BFE90, arguments, 2, &vehicle)) {
      fatal("selection returned dirty at column", (uint32_t)x);
    }
    printf("tile %ld,%ld is_known %" PRIu32 " veh_at %" PRId32 "\n", x, y,
           is_known, (int32_t)vehicle);
  }
}

struct map_tile {
  int32_t x, y;
  uint32_t is_known;
  int32_t vehicle;
};

/* The CSV x,y,is_known,veh_at of every tile, by row. Nothing reaches stdout
 * until every call returned clean, so a stopped scan leaves no partial CSV. */
static int print_map_csv(int32_t player) {
  int32_t width = (int32_t)read32(MAP_WIDTH);
  int32_t height = (int32_t)read32(MAP_HEIGHT);
  if (!map_scannable(width, height)) {
    fprintf(stderr, "map refused: %" PRId32 "x%" PRId32 "\n", width, height);
    return 0;
  }
  size_t capacity = ((size_t)width * (size_t)height + 1u) / 2u;
  struct map_tile *map = (struct map_tile *)calloc(capacity, sizeof *map);
  if (map == NULL) {
    fprintf(stderr, "out of memory\n");
    return 0;
  }
  size_t count = 0;
  for (int32_t y = 0; y < height; y++) {
    for (int32_t x = y % 2; x < width; x += 2) {
      uint32_t arguments[3] = {(uint32_t)x, (uint32_t)y, (uint32_t)player};
      uint32_t is_known = 0;
      uint32_t vehicle = 0;
      if (!call_guest(sub_00579840, arguments, 3, &is_known) ||
          !call_guest(sub_005BFE90, arguments, 2, &vehicle)) {
        fatal("map scan returned dirty at row", (uint32_t)y);
      }
      map[count++] = (struct map_tile){x, y, is_known, (int32_t)vehicle};
    }
  }
  printf("x,y,is_known,veh_at\n");
  for (size_t index = 0; index < count; index++) {
    printf("%" PRId32 ",%" PRId32 ",%" PRIu32 ",%" PRId32 "\n", map[index].x,
           map[index].y, map[index].is_known, map[index].vehicle);
  }
  free(map);
  return fflush(stdout) == 0 && !ferror(stdout);
}

static int load_guest(const char *path) {
  FILE *file = fopen(path, "rb");
  if (file == NULL) {
    perror(path);
    return 0;
  }
  size_t expected = HEAP_BASE - IMAGE_BASE;
  size_t got = fread(window + (IMAGE_BASE - STACK_BASE), 1, expected, file);
  int extra = fgetc(file);
  fclose(file);
  if (got != expected || extra != EOF) {
    fprintf(stderr, "%s: guest memory must have %zu bytes\n", path, expected);
    return 0;
  }
  return 1;
}

static int read_save(void) {
  size_t capacity = 1u << 20;
  save.data = (uint8_t *)malloc(capacity);
  while (save.data != NULL) {
    save.size += fread(save.data + save.size, 1, capacity - save.size, stdin);
    if (save.size < capacity) {
      return !ferror(stdin);
    }
    capacity *= 2u;
    uint8_t *grown = (uint8_t *)realloc(save.data, capacity);
    if (grown == NULL) {
      free(save.data);
    }
    save.data = grown;
  }
  return 0;
}

static int32_t field(uint32_t address) { return (int32_t)read32(address); }

int main(int argc, char **argv) {
  int map_csv = argc == 3 && strcmp(argv[2], "--map-csv") == 0;
  size_t tile_count = map_csv ? 0u : argc < 2 ? 1u : (size_t)argc - 2u;
  long *tiles = (long *)calloc(tile_count + 1u, sizeof *tiles);
  if (tile_count % 2u != 0 || tiles == NULL) {
    fprintf(stderr, "usage: load GUEST_MEMORY [X Y]... < SAVE\n"
                    "       load GUEST_MEMORY --map-csv < SAVE\n");
    return USAGE;
  }
  for (size_t index = 0; index < tile_count; index++) {
    char *end = NULL;
    errno = 0;
    tiles[index] = strtol(argv[index + 2u], &end, 10);
    if (end == argv[index + 2u] || *end != 0 || errno == ERANGE ||
        tiles[index] < INT32_MIN || tiles[index] > INT32_MAX) {
      fprintf(stderr, "bad coordinate %s\n", argv[index + 2u]);
      return USAGE;
    }
  }
  window = (uint8_t *)calloc(HEAP_END - STACK_BASE, 1);
  if (window == NULL) {
    fprintf(stderr, "out of memory\n");
    return USAGE;
  }
  g_mem_base = (ptrdiff_t)(uintptr_t)window - (ptrdiff_t)STACK_BASE;
  if (!load_guest(argv[1])) {
    return USAGE;
  }
  if (!read_save()) {
    fprintf(stderr, "cannot read the save from standard input\n");
    return USAGE;
  }

  uint32_t arguments[2] = {PATH_ADDRESS, 0};
  uint32_t status = 0;
  int clean = call_guest(sub_005A9760, arguments, 2, &status);
  if (map_csv) {
    int32_t player = field(PLAYER);
    int exit_status = 0;
    if (!clean) {
      fprintf(stderr, "load_daemon returned dirty\n");
      exit_status = FATAL;
    } else if (status != 0 || player < 0 || player >= PLAYER_COUNT) {
      fprintf(stderr, "load failed: status %" PRIu32 ", player %" PRId32 "\n",
              status, player);
      exit_status = USAGE;
    } else if (!print_map_csv(player)) {
      exit_status = USAGE;
    }
    free(tiles);
    free(save.data);
    free(window);
    return exit_status;
  }
  printf("status %" PRIu32 "\n", status);
  printf("returned %s\n", clean ? "clean" : "dirty");
  printf("input %zu bytes, read %zu\n", save.size, save.position);
  printf("remove refused %u\n", refused_removes);
  printf("heap 0x%08" PRIX32 "-0x%08" PRIX32 "\n", HEAP_BASE, heap_top);
  printf("digest memory %016" PRIx64 "\n", digest(IMAGE_BASE, HEAP_BASE));
  printf("digest heap %016" PRIx64 "\n", digest(HEAP_BASE, heap_top));
  printf("turn %" PRId32 "\n", field(TURN));
  printf("starting-year %" PRId32 "\n", field(STARTING_YEAR));
  printf("mission-year %" PRId32 "\n", field(MISSION_YEAR));
  printf("difficulty %" PRId32 "\n", field(DIFFICULTY));
  int32_t player = field(PLAYER);
  printf("player %" PRId32 "\n", player);
  if (player >= 0 && player < PLAYER_COUNT) {
    uint32_t record = PLAYERS + PLAYER_SIZE * (uint32_t)player;
    print_text("leader-name", record + 0x34u, NAME_LENGTH);
    print_text("leader-title", record + 0x4Cu, NAME_LENGTH);
    print_text("faction-noun", record + 0x2E4u, NAME_LENGTH);
    if (status == 0) {
      print_map_summary(player);
    }
  }

  uint32_t year_arguments[1] = {YEAR_BUFFER};
  uint32_t ignored = 0;
  int year_clean = call_guest(sub_005C89B0, year_arguments, 1, &ignored);
  print_text("popup-year", YEAR_BUFFER, YEAR_LENGTH);
  printf("year-call %s\n", year_clean ? "clean" : "dirty");
  if (status == 0 && player >= 0 && player < PLAYER_COUNT) {
    print_selection(player, tiles, tile_count);
  }
  free(tiles);
  free(save.data);
  free(window);
  return 0;
}
