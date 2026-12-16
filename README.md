# Confronto delle routine tradotte di Alien Crossfire

Gli strumenti di questo repository traducono in C routine di `terranx.exe` e le confrontano con il codice x86 originale: due routine di calcolo e il percorso con cui il gioco legge un salvataggio. Il contesto e il diario delle prove sono in [ANALISI.md](ANALISI.md).

Il repository non contiene file del gioco. Ogni comando legge l’eseguibile da un percorso esterno e scrive i prodotti in `build/`, una directory ignorata da Git.

## Requisiti

- [uv](https://docs.astral.sh/uv/) 0.11 o successivo. uv installa Python 3.12 e le dipendenze fissate in `uv.lock`.
- Un compilatore C per la macchina locale, preso da `CC` o da `cc`.
- Una copia di `terranx.exe` con SHA-256 `573fd44cf18392da7cd048e2d8c24a8e130034364f374647e34e79a6c621d6f4`.
- Per Android: NDK 27.2.12479018 e adb. Il programma cerca l’NDK in `ANDROID_NDK_ROOT`, poi in `ANDROID_HOME/ndk/27.2.12479018` e nelle directory predefinite dell’SDK. Cerca adb in `ADB`, nel `PATH` e in `ANDROID_HOME/platform-tools`.

## Comandi

Eseguire i comandi dalla directory del clone.

```sh
uv sync
uv run smac setup
uv run smac generate --exe "/percorso/di/terranx.exe"
uv run smac compare-host
uv run smac compare-android --serial emulator-5554
uv run smac load-host --save "/percorso/di/partita.SAV" --tile 32 20 --tile 31 19
uv run smac load-android --serial emulator-5554 --save "/percorso/di/partita.SAV"
```

- `setup` attiva l’hook di pre-commit in `.githooks/` e scarica pcrecomp.
- `generate` verifica SHA-256 e tabella delle sezioni del PE, traduce le routine e registra i risultati originali con Unicorn. Scrive `build/gen/lifted.c`, `build/gen/recomp_types.h` e un CSV per prova. Scrive anche il percorso di caricamento tradotto, `build/gen/load_lifted.c`, e la memoria ospite di partenza, `build/gen/guest.bin`.
- `compare-host` compila il programma di confronto per la macchina locale e lo esegue su entrambi i CSV.
- `compare-android` compila lo stesso programma per Android ARM64 e lo esegue sul dispositivo indicato da `--serial`. Il dispositivo deve riportare l’ABI `arm64-v8a`. I file vanno in una directory temporanea sotto `/data/local/tmp`, rimossa al termine.
- `load-host` carica ogni file indicato da `--save` con il percorso tradotto sulla macchina locale. `load-android` fa lo stesso sul dispositivo indicato da `--serial`. Per ogni salvataggio i comandi provano tre file: l’originale, la sua prima metà e una copia con il turno aumentato di 100. Il rapporto del programma deve coincidere byte per byte con quello del codice x86 sotto Unicorn. Le copie vanno in una directory temporanea sotto `build/`, rimossa al termine.

`compare-host` e `compare-android` si concludono con un controllo negativo. Il programma riceve una copia del CSV della mappa in cui il caso di bordo (0, 0)–(62, 0) su mappa circolare larga 64 ha un risultato atteso errato. Il comando fallisce se il programma non segnala esattamente quella discordanza.

Ogni comando esce con codice 1 e un messaggio `error:` quando una verifica fallisce.

## Le prove

| Prova | Routine | Casi |
| --- | --- | ---: |
| `vector-dist` | 0x004F8090–0x004F80CB, con `abs` a 0x00644F3A–0x00644F45 | 16.641 |
| `map-distance` | 0x005A5910–0x005A5987, con `abs` | 46.080 |

Gli intervalli escludono l’estremo finale. La griglia di `vector-dist` copre dx e dy da −64 a +64. La griglia di `map-distance` copre le larghezze 32, 64 e 80, le mappe piatte e circolari, tutte le coppie di ascisse e due ordinate di destinazione per ascissa. Il generatore controlla lo SHA-256 di ogni CSV: un cambiamento dell’oracolo o della griglia interrompe il comando.

Per ogni caso il programma di confronto verifica il valore di EAX, la posizione di ESP al ritorno e la conservazione di EBX, EBP, ESI ed EDI.

### Caricamento di un salvataggio

`load-host` e `load-android` chiamano `load_daemon` (0x005A9760) con un file esterno, poi la routine 0x005C89B0 che compone l’anno della finestra Load Game. I limiti del percorso tradotto sono in `src/smac_port/saveload.py`: le routine tradotte, le funzioni della libreria C sostituite da adattatori e le chiamate che interrompono la prova. Il rapporto contiene il codice di ritorno, i byte letti, un’impronta FNV-1a della memoria ospite e dello heap, il turno, gli anni, la difficoltà e i nomi del giocatore. Il comando fallisce se l’oracolo carica la prima metà del file o se il turno modificato non arriva nel rapporto.

Con `--tile X Y`, ripetibile, dopo un caricamento riuscito i comandi chiamano le routine originali `is_known` (0x00579840) e `veh_at` (0x005BFE90) e stampano i loro risultati grezzi. `known-tiles K of N` conta le caselle per cui `is_known` restituisce un valore diverso da 0 per la fazione attiva, su tutte le N caselle della mappa. `tile X,Y is_known K veh_at V` riporta le due chiamate su una casella. `is_known 0` indica una casella mai vista dalla fazione. `veh_at -1` indica una casella senza unità; `veh_at` non tiene conto di ciò che la fazione conosce. Una casella fuori dalla mappa o con X + Y dispari, che non esiste nella griglia del gioco, stampa `invalid` senza chiamate al codice ospite.

Il programma `load` scrive anche la mappa completa direttamente dal salvataggio, senza rapporto. `uv run smac generate` produce `build/gen/guest.bin` e `uv run smac load-host` compila `build/host/load`:

```sh
build/host/load build/gen/guest.bin --map-csv < "/percorso/del/salvataggio.SAV" > map.csv
```

L’uscita è il CSV `x,y,is_known,veh_at` letto da `viewer/`, con terminazioni LF. La prima riga è l’intestazione. Segue una riga per ogni casella con X + Y pari, per righe crescenti di Y e poi di X. I valori sono i risultati grezzi di `is_known` e `veh_at` per la fazione attiva del file. Il programma scrive il CSV solo dopo che `load_daemon` è tornato pulito con codice 0 e dopo che tutte le chiamate della scansione sono tornate pulite. Un caricamento rifiutato dal gioco, una fazione attiva fuori da 0–7, una mappa fuori da 1–512 per lato e il flag 0x009B228C diverso da 0 terminano con codice 2. Una chiamata che lascia la pila o i registri alterati termina con codice 3. In questi casi l’uscita standard resta vuota e il motivo è sull’errore standard. Se la scrittura dell’uscita fallisce, il programma termina con codice 2 e il CSV può essere parziale: usare sempre il codice di uscita, non la sola presenza del file. L’opzione non accetta caselle sulla stessa riga di comando, e non esiste ancora un comando `smac` che la esegue sull’emulatore.

### Selezione a tocco su Android

`viewer/` contiene una pagina HTML senza dipendenze. La pagina legge un CSV `x,y,is_known,veh_at`, come quelli scritti dalla prova di selezione, disegna le caselle come rombi sfalsati e descrive la casella toccata. Le caselle sconosciute sono scure e non mostrano unità, anche quando `veh_at` ne riporta una. Il nome di un’unità compare solo se un CSV `id,name` fornito a parte lo riporta. Senza quel file la pagina mostra il solo numero dell’unità.

La pagina e i dati vanno in una directory temporanea fuori dal clone. Servono Python 3, adb e Chrome sul dispositivo.

```sh
dir=$(mktemp -d)
cp viewer/index.html viewer/grid.js "$dir"/
cp "/percorso/della/mappa.android.csv" "$dir"/map.csv
cp "/percorso/dei/nomi.csv" "$dir"/units.csv   # facoltativo
adb -s emulator-5554 reverse tcp:8000 tcp:8000
python3 -m http.server 8000 --bind 127.0.0.1 --directory "$dir"
```

Sul dispositivo aprire `http://localhost:8000/` in Chrome. La pagina carica `map.csv` e `units.csv` dalla stessa directory. Se mancano, i due campi file in alto li leggono dal dispositivo. Al termine eseguire `adb -s emulator-5554 reverse --remove tcp:8000` e cancellare la directory temporanea.

I test della pagina usano solo Node 20 o successivo: `node --test viewer/grid.test.js`. Il gate non li esegue.

### App Android

`app/` contiene un’app di studio senza permessi, per Android 10 (API 29) o successivo su ARM64, come il programma `load`. Il pulsante Apri salvataggio apre il selettore documenti di Android, nella cartella Download. Il tasto Indietro chiude il selettore senza scegliere. Per ogni file scelto l’app crea una directory nuova nella propria cache e vi copia il salvataggio e la memoria ospite. Poi esegue due volte il programma `load` ARM64: con `--map-csv` per la mappa e senza opzioni per il rapporto ordinario. Al termine, anche dopo un errore, cancella la directory. Una nuova scelta interrompe il caricamento in corso.

Dal rapporto l’app mostra una riga di stato: `NOME: anno A, basi B, caselle conosciute K`, dove A è il Mission Year e B il numero totale di basi. Il visualizzatore di `viewer/` compare sotto la riga solo dopo un caricamento riuscito. Durante un caricamento e dopo un errore resta nascosto. Un file rifiutato dal gioco mostra `NOME: file non valido (motivo).`. La WebView usa l’origine sintetica `https://smac.invalid/`, servita dall’app senza rete: pagina, `grid.js` e l’ultima `map.csv`. Ogni altro indirizzo riceve 403. Con `?app` la pagina nasconde i due campi file.

Requisiti, oltre a quelli di `load-android`:

- Android SDK con build-tools che contengono `aapt`, `d8`, `zipalign` e `apksigner`, e una piattaforma `android-29` o successiva. Lo script usa `ANDROID_HOME`, poi `ANDROID_SDK_ROOT`, poi `~/Library/Android/sdk`, e sceglie le versioni più recenti. `ANDROID_BUILD_TOOLS` e `ANDROID_JAR` le sostituiscono.
- JDK 11 o successivo, con `javac` e `keytool` nel `PATH`.
- `build/gen/guest.bin` da `uv run smac generate` e `build/android/load` da `uv run smac load-android`.

```sh
/usr/bin/time -l sh app/build.sh
adb -s SERIALE install -r build/app/smac-viewer.apk
```

Lo script lavora senza rete e scrive tutto in `build/app/`. Il programma `load` entra nell’APK come `lib/arm64-v8a/libsmacload.so`. Il manifesto chiede l’estrazione delle librerie native, e l’app esegue il programma dalla loro directory, `nativeLibraryDir`. La memoria ospite entra come asset `guest.bin`. La firma usa `~/.android/debug.keystore`. Se manca, lo script crea `build/debug.keystore` e lo riusa nelle build successive.

Prova di accettazione: con il dispositivo sbloccato e l’app installata, eseguire

```sh
uv run python app/acceptance.py --serial SERIALE \
  --save-2101 "/percorso/del/2101.SAV" --save-2102 "/percorso/del/2102.SAV" \
  --screens build/app/acceptance
```

Lo script copia in `/sdcard/Download` i due salvataggi e la prima metà del 2101, con nomi `smac-ETICHETTA-2101.SAV`, `-2102.SAV` e `-half.SAV`. Poi apre in sequenza 2101, 2102, la metà e di nuovo 2101, toccando il pulsante e il nome del file nel selettore. Dopo ogni scelta legge dalla riga di stato del file anno, basi totali e caselle conosciute, e controlla se la WebView della mappa è visibile. Valori attesi: 2101, 4 e 21 con la mappa; 2102, 5 e 21 con la mappa; per la metà, `non valido` senza mappa; di nuovo 2101, 4 e 21 con la mappa. Al termine, anche in caso di errore, cancella i file copiati e chiude l’app. Con `--screens` salva una schermata per passo, per controllare a vista il disegno della mappa. Lo script fallisce se il nome del file non è visibile nel selettore. Durante l’attesa si può scorrere l’elenco per portare il file sullo schermo.

## Controlli

`uv run smac-gate` esegue tutti i controlli senza rete: lock delle dipendenze, ruff, mypy, clang-format, avvisi di clang con `-Weverything` sul C scritto a mano e i test di regressione. L’hook di pre-commit esegue lo stesso comando.

La configurazione di ruff, mypy e clang-format è in `pyproject.toml` e `.clang-format`. `uv lock` accetta solo distribuzioni pubblicate da almeno sette giorni (`exclude-newer` in `pyproject.toml`).

## Dipendenze

| Dipendenza | Versione | Licenza |
| --- | --- | --- |
| [pcrecomp](https://github.com/sp00nznet/pcrecomp) | commit `904ac31`, archivio verificato con SHA-256 | MIT |
| capstone | 5.0.6 | BSD-3-Clause |
| unicorn | 2.1.4 | GPL-2.0 |
| ruff, mypy, pytest | fissate in `uv.lock` | MIT |

GitHub genera l’archivio di pcrecomp al momento della richiesta. Se GitHub cambia la compressione, lo SHA-256 cambia e `setup` o `generate` falliscono anche con il commit corretto.
