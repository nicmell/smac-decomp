# Selezione di caselle: risultati del 15 dicembre 2026

Codice al commit `d384211`. Routine originali eseguite: `is_known` (0x00579840) e `veh_at` (0x005BFE90), nell’oracolo x86 sotto Unicorn e tradotte con pcrecomp nel programma `load`. Log completi in locale, in `.mac/selection-validation/`.

## Ingressi

| File | SHA-256 |
| --- | --- |
| terranx.exe | `573fd44cf18392da7cd048e2d8c24a8e130034364f374647e34e79a6c621d6f4` |
| 2026-12-15-124609.SAV | `ba6cc2c13c9712199ab85c5cf0a867545a4afc3df8355269f4b395cc2f9bedd8` |
| 2026-12-15-170554.SAV | `ff7aec885d11322c50b667dcf24f7c37d4baef02b4858e0b6149d9afd53ab8b2` |
| build/gen/guest.bin | `e2a2d10ede1451d4db6ed0da1e9c189d52bd951b4acc72d304474528d7976bad` |

## Comandi

```sh
uv run smac generate --exe .mac/game/terranx.exe
uv run smac load-host --save .mac/reference-saves/*.SAV --tile 32 20 --tile 31 19 --tile 33 21 --tile 31 17 --tile 0 0 --tile 1 0 --tile 48 0
uv run smac load-android --serial emulator-5580 --save .mac/reference-saves/*.SAV --tile 32 20 --tile 31 19 --tile 33 21 --tile 31 17 --tile 0 0 --tile 1 0 --tile 48 0
```

## Piattaforme

- macOS: `uname -m` arm64; `build/host/load` è un Mach-O 64-bit arm64.
- Android: AVD Pixel 8a, API 36, `ro.product.cpu.abi` arm64-v8a, `uname -m` aarch64; `build/android/load` è un ELF 64-bit.

Entrambi i comandi sono terminati con codice 0. Ogni rapporto del programma coincide byte per byte con quello dell’oracolo. Le righe stampate dai due comandi sono identiche.

## Uscita

Righe di riepilogo e di selezione di `load-host`, uguali per i due salvataggi e per le copie con il turno modificato. Le prime metà dei file non vengono caricate e non hanno righe di selezione.

```
  map 48x48
  own-bases 1 of 4: 0(32,20)
  own-units 1 of 12: 6(32,20)p2
  known-tiles 21 of 1152
  tile 32,20 is_known 1 veh_at 6
  tile 31,19 is_known 1 veh_at -1
  tile 33,21 is_known 1 veh_at -1
  tile 31,17 is_known 1 veh_at -1
  tile 0,0 is_known 0 veh_at -1
  tile 1,0 invalid
  tile 48,0 invalid
```

Il 2102 ha le stesse righe, salvo `own-bases 1 of 5: 0(32,20)` e `own-units 1 of 11: 6(32,20)p2`.

## Confronto di tutte le caselle

Una seconda prova dal clone separato ha passato a `--tile` tutte le 1.152 coordinate valide di ciascun turno, in ordine di riga. Per ogni coordinata, la coppia restituita da ARM64 (visibilità, ID dell’unità in cima alla pila) coincide con una scansione x86 indipendente. Il confronto copre 2.304 posizioni su ciascuna piattaforma.

| Turno | Conosciute | Occupate, incluse quelle sconosciute | Differenze macOS | Differenze Android | SHA-256 del CSV Android |
| --- | ---: | ---: | ---: | ---: | --- |
| 2101 | 21 | 10 | 0 | 0 | `388247a79159ecb5135558bdfc1ced90c8edfe2cc1e9d97b8dd575877a785e9a` |
| 2102 | 21 | 11 | 0 | 0 | `47624e6d2a214354aaed158076a43bba069e86054764a5ba7373805e04410b04` |

I CSV locali in `.mac/selection-validation/*.android.csv` riportano le colonne `x,y,is_known,veh_at` con terminazioni LF. A (3,5) i due salvataggi danno `0,0` per visibilità e unità: il secondo zero identifica un’unità presente su una casella sconosciuta.
