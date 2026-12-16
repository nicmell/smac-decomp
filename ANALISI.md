# Sid Meier’s Alpha Centauri su Mac e Android

Studio privato. Il primo obiettivo è usare l’espansione Alien Crossfire (terranx.exe) in una finestra macOS. Il secondo è valutare un port Android ARM64 che traduca staticamente la logica x86 e usi i dati dell’installazione originale.

## 15 dicembre 2026 — menu principale raggiunto sul Mac

- Mac Apple M5, macOS 26.6.2 arm64. Rosetta verificata eseguendo un processo x86_64.
- Wine Stable 11.0_1 è estratto in `.mac/wine`. L’archivio della [release macOS](https://github.com/Gcenx/macOS_Wine_builds/releases/tag/11.0_1) ha SHA-256 `b50dc50ec7f41d58b115a6b685d4d1315ba3c797bd3aa0f49213f2703cb82388`, verificato prima dell’estrazione. Il prefisso Wine è in `.mac/prefix`, la copia di gioco in `.mac/game`.
- Primo avvio con le impostazioni originali, incluso `DirectDraw=0`. Wine ha riportato un accesso in lettura a 0x00000008 all’indirizzo 0x004D5795. Log in `.mac/session.log`.
- Al secondo avvio, dopo l’inizializzazione del prefisso, ho impostato `DisableOpeningMovie=1` nella copia di `Alpha Centauri.Ini`. Il menu principale è apparso in una finestra di 1024 × 768 punti. Cattura della finestra in `.mac/verifica.png`. Il ruolo del filmato nel crash resta da isolare. Partita, audio e salvataggi ancora da provare.

## 15 dicembre 2026 — Alien Crossfire verificato

Il bersaglio precisato è `terranx.exe`. Avviata la copia in `.mac/game` con il prefisso già configurato. La finestra Wine misura 1024 × 768 punti e mostra il titolo Alien Crossfire con il menu principale. Cattura del menu in `.mac/verifica-terranx.png`. Log in `.mac/terranx-session.log`. Da verificare partita, audio e salvataggio.

IDA Free 9.5 ha aperto il file nella cartella originale e ha mostrato il database `terranx.exe.i64` in caricamento. Image base 0x00400000, entry point RVA 0x00246C9D. Il database storico di OpenSMACX è in `OpenSMACX/terranx_ORIG_200_v3_7.5.SP3.idb`. La corrispondenza della sua revisione con il PE locale resta da verificare. Per collegare la sessione corrente, in IDA scegliere **Edit → Plugins → MCP** e usare l’indirizzo indicato in Output.

Per riaprire il gioco dopo averlo chiuso, dalla cartella che contiene questo documento:

```sh
(
  cd .mac/game || exit 1
  WINEPREFIX="$(cd ../prefix && pwd)" WINEDLLOVERRIDES='mscoree,mshtml=' \
    MVK_CONFIG_LOG_LEVEL=0 WINEDEBUG=-all \
    '../wine/Wine Stable.app/Contents/Resources/wine/bin/wine' \
    explorer /desktop=SMAX,1024x768 terranx.exe
)
```

## Materiale per il port

- Per il confronto storico, il gioco base è `Sid Meier's Alpha Centauri/terran.exe`, PE32 i386, SHA-256 `f3d10f92d2b4b5d6ce0cdef740f8af3ce90c8f97cbe7707932888c052ec79ced`. La copia nella radice è identica. Image base 0x00400000, entry point RVA 0x002616BD. IDA MCP ha risposto a `initialize` via POST su `http://127.0.0.1:13337/mcp`.
- Entrambi gli eseguibili importano ADVAPI32, SHELL32, DDRAW, KERNEL32, USER32, GDI32, WINMM, MSVFW32, DSOUND, comdlg32 e DPLAYX. L’elenco statico identifica i sottosistemi da indagare. Per stabilire quali servono al menu occorre osservare l’avvio.
- L’espansione `terranx.exe` ha SHA-256 `573fd44cf18392da7cd048e2d8c24a8e130034364f374647e34e79a6c621d6f4`. OpenSMACX al commit `2f7f4e24faddbaa5b97ee76d5e3dccfd855e4a8c` documenta 420 funzioni decompilate e reindirizzate in una DLL x86. Il [patcher](https://github.com/b-casey/OpenSMACX/blob/2f7f4e24faddbaa5b97ee76d5e3dccfd855e4a8c/tools/opensmac_patcher.py) scrive a offset fissi dell’espansione. Usare sorgenti e nomi per riconoscere funzioni omologhe in IDA, verificando ogni corrispondenza sulla revisione locale di terranx.exe.
- [pc_decomp_ts2](https://github.com/phys-winner/pc_decomp_ts2) traduce il codice ospite x86 in C e lo compila per ARM con un runtime Win32. La configurazione e gli adattamenti del motore dipendono dalla revisione del gioco.

## Ripresa proposta

1. Da Quick Start, raggiungere la mappa, avanzare un turno e salvare. Chiudere il gioco e ricaricare il salvataggio. Conservare posizione, turno e salvataggio per il confronto con Android.
2. Prima di scegliere la struttura del port, identificare in IDA una funzione deterministica raggiunta durante il turno. Misurare ingressi, risultato e memoria modificata nell’originale. Verificare che il traduttore possa generare C per quella funzione e riprodurre le stesse osservazioni su ARM64.
3. Solo dopo questa prova, tracciare il percorso fino al menu e le chiamate effettive a Win32, grafica e file. Usare la traccia per stimare il lavoro di adattamento e sottoporre il piano di implementazione a revisione. Primo traguardo visibile su Android: menu renderizzato e reattivo al tocco.

## 15 dicembre 2026 — collegamento IDA e prima funzione candidata

- MCP raggiungibile da questo Mac su `http://127.0.0.1:13337/mcp`. IDA identifica `start` a 0x00646C9D. I primi 32 byte letti dal database coincidono con quelli all’entry point del PE. SHA-256 identico per originale e copia Wine.
- La funzione a 0x004F8090 ha 29 istruzioni, prende due interi e chiama soltanto `abs`. Il disassemblato corrisponde a `vector_dist(int, int)` in [map.cpp](https://github.com/b-casey/OpenSMACX/blob/2f7f4e24faddbaa5b97ee76d5e3dccfd855e4a8c/src/map.cpp). Calcola una distanza sulla mappa. La corrispondenza riguarda questa funzione specifica.
- Prima prova proposta per il port: raccogliere ingressi e risultati della routine x86 per distanze nulle, negative e asimmetriche, quindi confrontarli con quelli del codice tradotto su ARM64. Questa sessione ha verificato la corrispondenza statica. L’esecuzione della routine durante un turno e il confronto ARM64 restano da verificare.

## 15 dicembre 2026 — prima ricompilazione statica eseguita su ARM64

La routine di distanza di Alien Crossfire e la sua dipendenza sono state tradotte direttamente dal PE e compilate su Apple Silicon. Il confronto copre tutte le 16.641 coppie di interi (dx, dy) nel quadrato da −64 a +64, estremi inclusi.

| Percorso | Risultato |
| --- | --- |
| Byte x86 del PE eseguiti con Unicorn 2.1.4 in modalità i386 | 16.641 ritorni al chiamante. Risultati originali in `.mac/vector-dist/x86.csv` |
| C++ di OpenSMACX compilato per macOS ARM64 | 16.641 valori di ritorno coincidenti con l’originale |
| C generato dai byte x86 con pcrecomp, compilato per macOS ARM64 | 16.641 valori di ritorno coincidenti. Per ogni chiamata verificati anche ESP al ritorno e conservazione di EBX, ESI, EDI ed EBP |
| Stesso C compilato con Android NDK 27.2.12479018 per API 29 | Libreria ELF AArch64 in `.mac/vector-dist/libvector_dist.so` collegata con controllo dei simboli irrisolti. Entrambe le funzioni esportate. Esecuzione su Android ancora da verificare |

### Come riprendere la prova

La cartella di lavoro è `.mac/vector-dist/`. Il PE è `.mac/game/terranx.exe`, con SHA-256 indicato sopra. Il riferimento x86 usa la sezione .text caricata al suo indirizzo virtuale e uno stack i386 con indirizzo di ritorno sentinella. Il CSV riporta dx, dy e risultato EAX, con SHA-256 `f009b074fcac0f7f0ddfc92d11e363b5111327d650454a45e61161e9bad3ca09`.

Il generatore è [pcrecomp 904ac31](https://github.com/sp00nznet/pcrecomp/tree/904ac3129d0c9d05efbeec19a1dce6abbe7f5d26), revisione indicata da pc_decomp_ts2, usata qui nella versione upstream. Capstone 5.0.6 e Unicorn sono in `.mac/analisi-env`. Il generatore ha ricevuto due intervalli con estremo finale escluso: 0x004F8090–0x004F80CB e 0x00644F3A–0x00644F45 (abs). Sono state usate le funzioni linear_disassemble_function e lift_function_linear in tools/lift/generate.py e le definizioni di stato del suo difftest. C generato in `.mac/vector-dist/lifted.c`, libreria macOS in `.mac/vector-dist/lifted.dylib`. Il confronto C++ indipendente usa vector_dist.cpp e reference.dylib nella stessa cartella.

Compilazioni a un job con ottimizzazione -O2, misurate con /usr/bin/time -l sul Mac.

| Artefatto | Tempo reale | RSS massimo |
| --- | ---: | ---: |
| Riferimento OpenSMACX per macOS | 0,24 s | 39.239.680 byte |
| Traduzione per macOS | 0,07 s | 40.943.616 byte |
| Traduzione per Android | 0,27 s | 41.271.296 byte |

Prossima verifica: caricare libvector_dist.so nell’emulatore Android ARM64 e confrontare i ritorni con lo stesso CSV. È configurato un AVD Pixel_8a; al termine di questa prova adb non riportava dispositivi connessi. Resta poi da scegliere un percorso del gioco che coinvolga dati reali, prima di stimare il lavoro sui servizi Win32 e sul menu.

## 15 dicembre 2026 — prima routine eseguita su Android

L’emulatore Pixel 8a (Android API 36, arm64-v8a) ha caricato la libreria destinata ad API 29. Un processo nativo ha invocato la funzione per ciascuna delle 16.641 righe del CSV x86, verificando il risultato EAX, la posizione di ESP al ritorno e i valori iniziali di EBX, EBP, ESI ed EDI. Tutti i confronti sono passati. Il CSV arriva da Unicorn. Questa prova misura l’esecuzione di una routine isolata con uno stack ospite sintetico.

Controllo negativo: sostituito il risultato atteso della prima coppia (−64, −64) con −1. Il processo ha riportato 64 come risultato effettivo ed è uscito con codice 3. La copia del CSV sul Mac conserva i risultati originali.

Per ripetere sullo stesso Mac, avviare un AVD ARM64, copiare `.mac/android-run/compare`, `.mac/vector-dist/libvector_dist.so` e `.mac/vector-dist/x86.csv` nella stessa directory temporanea di adb. Nella shell Android, dalla directory della prova, eseguire `chmod 700 compare && ./compare < x86.csv`. Il programma cerca la libreria accanto al proprio eseguibile. In questa sessione l’AVD è stato avviato in modalità read-only, senza snapshot, e spento a fine prova. Compilazione del programma di confronto: 1 job, 0,32 s, RSS massimo 40.960.000 byte. Emulatore: 1 istanza da 2.048 MiB di RAM guest, 27,52 s complessivi, RSS massimo 4.274.651.136 byte.

### Prossimo confronto con lo stato della mappa

Nel PE locale l’intervallo 0x005A5910–0x005A5987 (fine esclusa) contiene la variante di vector_dist che riceve le coordinate di due caselle. Il binario incorpora il calcolo della distanza orizzontale e legge il bit 0 a 0x0094988C, la soglia a 0x0068FAF0 e la larghezza a 0x00949870. Gli indirizzi corrispondono alle variabili MapIsFlat, MapLongitude e MapLongitudeBounds di OpenSMACX. Il ramo che attraversa il bordo scatta se il bit è zero e la distanza orizzontale supera la soglia. Confrontare mappe piatte e circolari, includendo il caso esattamente sulla soglia e il primo oltre. Per collegare la prova a una partita reale occorrono ancora un salvataggio e lo stato osservato nel gioco.

## 15 dicembre 2026 — distanza fra caselle su Android

Tradotta anche la routine a quattro coordinate. La prova copre 46.080 casi con tre larghezze (32, 64 e 80), entrambe le forme di mappa, tutte le coppie di ascisse valide e due ordinate di destinazione con la parità della griglia di Alien Crossfire. La routine x86 e la versione tradotta su Android hanno ricevuto gli stessi valori delle tre variabili globali. Tutti i risultati coincidono. Su Android anche ESP e i quattro registri preservati hanno avuto i valori attesi al ritorno.

Esempio osservato per le caselle (0, 0) e (62, 0) su una mappa larga 64: la funzione restituisce 1 sulla mappa circolare e 46 su quella piatta. Il caso esercita il cambio di ramo al bordo con identiche coordinate di ingresso.

Prova ripetibile sul Mac con gli artefatti locali in `.mac/map-distance/`. Copiare `compare` e `x86.csv` in una directory temporanea dell’AVD ARM64 ed eseguire `chmod 700 compare && ./compare < x86.csv`. SHA-256 del CSV: `27199be688d66fdc6756bea9bd6e8bd93ca408a164e9fc439a4327bba294bb50`. Compilazione del confronto Android con il C tradotto: 1 job, 0,30 s, RSS massimo 43.941.888 byte. Il compilatore ha segnalato la perdita del qualificatore volatile nella copia dei cinque argomenti sullo stack del banco di prova. Emulatore: 1 istanza da 2.048 MiB guest, 15,55 s, RSS massimo 2.722.512.896 byte.

Il prossimo traguardo è un salvataggio di riferimento di Alien Crossfire: avviare una partita nel prefisso Wine locale, avanzare un turno e verificare il caricamento a freddo. I due confronti Android usano dati sintetici e restano indipendenti dall’avvio del gioco completo.

## Piano per la prima feature — riprodurre le prove da un clone pulito

Il clone contiene il diario. Per ricreare i 62.721 confronti oggi servono anche file preparati sul primo Mac. La prima feature deve generare tutto a partire da un percorso a terranx.exe, dalle dipendenze fissate e dal toolchain. Il riferimento è tools/lift_sims2.py di pc_decomp_ts2 per l’identificazione del PE e la traduzione delle funzioni.

1. Preparare il comando dei controlli e un comando di generazione. Verificare SHA-256 prima della generazione, risolvere gli indirizzi attraverso le sezioni PE e usare la revisione già provata di pcrecomp. Scrivere i prodotti in una directory ignorata da Git.
2. Generare in locale il riferimento x86 con Unicorn. Compilare il C tradotto e un piccolo programma di confronto per il Mac ARM64 e per Android. Eseguire quest’ultimo via adb su un emulatore esplicitamente selezionato.
3. Scrivere prima i test per tre difetti: una revisione diversa accettata agli indirizzi della revisione nota; un risultato ARM64 errato al bordo della mappa accettato come valido; una prova interrotta prima dell’ultimo caso registrata come completa. Verificare i percorsi pubblici dei comandi.
4. Collaudare da un checkout separato, con il solo percorso esterno all’EXE e senza usare CSV, librerie o runner già pronti. Accettazione: 16.641 e 46.080 corrispondenze, fallimento osservabile sul controllo negativo, output generato fuori dal commit. Registrare i comandi e le misure.

## 15 dicembre 2026 — prove riprodotte da un clone pulito

La prima feature è implementata secondo il piano. I comandi e le dipendenze sono descritti in README.md.

Collaudo da un clone in un percorso con spazi e apostrofo, senza `.mac/` né `build/`, con il solo percorso esterno a terranx.exe: `uv sync`, `uv run smac setup`, `uv run smac generate --exe …` e `uv run smac compare-host`. Sul Mac ARM64 sono risultate 16.641 e 46.080 corrispondenze. Il controllo negativo è fallito come atteso alla riga 4.221, con risultato atteso 2 ed effettivo 1. I due CSV generati hanno gli SHA-256 registrati nelle voci precedenti, comprese le terminazioni CRLF. Il generatore ora li verifica a ogni esecuzione. Il C tradotto coincide con quello in `.mac/` a meno del preambolo. Lo stesso comando ha funzionato anche lanciato da un’altra directory con `uv run --project`.

Su Android, l’AVD Pixel 8a è stato avviato senza finestra, in modalità read-only e senza snapshot, sulla porta 5580. `uv run smac compare-android --serial emulator-5580` ha dato le stesse corrispondenze e lo stesso esito del controllo negativo. La directory remota sotto `/data/local/tmp` è stata rimossa al termine. Un serial inesistente produce un errore senza compilare né copiare file.

Il programma di confronto scrive argomenti e variabili globali con scritture tipizzate a 32 bit nella finestra ospite. La compilazione per Android non riporta più l’avviso sul qualificatore volatile. Ciascuno dei tre test di regressione fallisce quando si reintroduce il suo difetto: controllo SHA-256 rimosso, confronto del risultato rimosso, conteggio dei casi ignorato.

Misure con /usr/bin/time -l, 1 job ciascuna.

| Esecuzione | Tempo reale | RSS massimo |
| --- | ---: | ---: |
| `smac generate` con pcrecomp già scaricato | 0,72 s | 62.226.432 byte |
| Compilazione del confronto per macOS | 0,25 s | 42.369.024 byte |
| `smac compare-host`, compilazione inclusa | 0,15 s | 43.843.584 byte |
| Compilazione del confronto con NDK 27.2.12479018 | 0,33 s | 44.433.408 byte |
| `smac compare-android`, compilazione e adb inclusi | 1,11 s | 44.318.720 byte |
| Emulatore, 2.048 MiB guest, avvio e spegnimento | 29,44 s | 3.932.569.600 byte |
| `smac-gate` | 0,32 s | 49.610.752 byte |

Il primo `smac generate` in un clone scarica anche l’archivio di pcrecomp: 3,6 s complessivi su questa rete. GitHub genera l’archivio al momento della richiesta. Un cambio di compressione cambierebbe lo SHA-256 e fermerebbe `setup` e `generate` anche con il commit corretto.

## 15 dicembre 2026 — recupero della partita Wine

L’avvio della partita di prova ha scritto `Alpha Centauri Autosave 1.SAV` alle 12:46:09 locali. Il log della sessione segnala una lettura non gestita a 0x00004ECD con istruzione a 0x7BF21139. Il file appena scritto misura 196.958 byte e differisce dallo slot omonimo presente nell’installazione iniziale.

Copia di riferimento fuori dalla rotazione in `.mac/reference-saves/2026-12-15-124609.SAV`, SHA-256 `ba6cc2c13c9712199ab85c5cf0a867545a4afc3df8355269f4b395cc2f9bedd8`. Per ricaricarla, nel menu di Alien Crossfire scegliere Load Game e `Reference-124609.SAV`, copia collocata in `.mac/game/saves/`. In un nuovo processo Wine il gioco ha identificato la fazione Consciousness, difficoltà Citizen, anno 2101. Dopo la conferma ha mostrato la mappa, Alpha Prime e lo Scout Patrol. Cattura in `.mac/reference-saves/load.png`. È verificato il caricamento a freddo della partita iniziale. Il passaggio all’anno 2102 resta da verificare.

## 15 dicembre 2026 — autosalvataggio dopo «Concludi turno»

Alle 17:05:54 lo slot automatico 1 ha ricevuto un file di 197.222 byte. Lo slot 2 coincide byte per byte con il riferimento del 2101. La copia del nuovo file conservata fuori dalla rotazione è `.mac/reference-saves/2026-12-15-170554.SAV`, SHA-256 `ff7aec885d11322c50b667dcf24f7c37d4baef02b4858e0b6149d9afd53ab8b2`.

In un nuovo processo, Load Game ha identificato difficoltà Citizen, Consciousness e Mission Year 2102. Cattura in `.mac/reference-saves/mission-after-turn.png`. Dopo la conferma il gioco si è chiuso. Seconda prova dalla cartella saves con la copia Reference-170554.SAV, dopo aver azzerato la voce Latest Save nella configurazione di lavoro per aprire il selettore in quella directory. Il log `.mac/reference-load-170554-retry.log` mostra la stessa eccezione di accesso all’indirizzo istruzione 0x7BF21139 vista in `.mac/reference-load.log` durante «Concludi turno». Il gioco legge i metadati del nuovo anno. Il caricamento fino alla mappa e la causa dell’errore restano da verificare. Entrambe le copie di riferimento hanno mantenuto le impronte registrate.

## Priorità del port dopo il recupero dei due turni

Il crash è riproducibile sotto Wine; manca un confronto su Windows con lo stesso eseguibile e lo stesso salvataggio per attribuirne la causa. Sospendere la diagnosi finché il port può proseguire con i dati già raccolti. Il 2101 è il riferimento per la mappa. Per il 2102 sono confermati l’anno e la fazione nella schermata di caricamento.

I due SAV restano nella directory locale ignorata `.mac/reference-saves/`. Entrambi contengono parte del percorso di lavoro in UTF-16. Il repository pubblico conserva le impronte e le osservazioni delle prove; un altro collaboratore potrà usare i propri salvataggi come input esterni.

1. Individuare in IDA la routine con cui terranx.exe legge i metadati mostrati da Load Game. Seguire solo le chiamate che servono fino alla restituzione dell’anno e della fazione.
2. Tradurre quel percorso con il generatore esistente e fornirgli i byte di un SAV esterno. Collaudare dal terminale prima su macOS ARM64, poi sull’emulatore Android. Risultato atteso: Consciousness in entrambi i file, anno 2101 nel primo e 2102 nel secondo.
3. Estendere il caricamento al 2101 fino a riprodurre lo stato osservato sulla mappa, inclusi Alpha Prime e lo Scout Patrol. Identificare lungo questo percorso gli accessi a file e memoria che il runtime deve supportare.
4. Primo traguardo interattivo su Android: aprire il 2101, disegnare la mappa e selezionare un’unità con il tocco. Affrontare poi l’avanzamento di turno. Se emerge la stessa anomalia nel codice tradotto, confrontare con l’originale su Windows prima di assumerne il comportamento come riferimento.

## 15 dicembre 2026 — metadati dei due SAV letti dal percorso tradotto

Il passo 2 del piano è implementato per i metadati della finestra Load Game. Il codice originale del gioco decodifica i due SAV esterni sul Mac ARM64 e sull’emulatore Android ARM64. Il rapporto coincide byte per byte con quello del codice x86 eseguito da Unicorn. È tradotta solo la lettura: la preparazione della partita dopo il caricamento resta fuori dalla prova.

### Percorso individuato

In IDA, in sola lettura, la finestra Load Game (0x005AAAB0) chiama `load_daemon` (0x005A9760), indirizzo confermato da OpenSMACX. `load_daemon` apre il file con 0x00634BB0 e legge la stringa `TERRAN` con 0x0057D1F0. Poi legge la versione, che deve valere almeno 86, e chiama il serializzatore 0x005A6AC0 in modalità lettura. Il serializzatore legge con `fread` un blocco di 0x398 byte a 0x009A6490. Nel blocco ci sono il turno (0x009A64D4), l’anno della missione (0x009A64D8) e la difficoltà (0x009A64C4). Dal file arrivano anche l’indice del giocatore (0x00939284), le otto voci dei giocatori a 0x00946A50 e l’anno iniziale (0x0094B4D0). La finestra compone l’anno con 0x005C89B0, cioè turno più anno iniziale. Gli offset del file non sono stati dedotti dai due SAV. L’oracolo registra ogni `fread` e il controllo controfattuale ricava da questa traccia la posizione del turno.

### Confine della traduzione

Sono tradotte con pcrecomp 904ac31 28 routine: `load_daemon`, le 25 routine della sua chiusura che il caricamento raggiunge, `abs` e 0x005C89B0. L’elenco con gli intervalli è `LOAD_LIFTED` in `src/smac_port/saveload.py`. Il C generato misura 495.845 byte. 0x005D4680 termina con una chiamata a `exit`; il generatore ora accetta questo caso con `noreturn_tail`. Il file generato dichiara tutte le routine che definisce o chiama, perché `load_daemon` precede le routine che chiama.

Sedici funzioni sono adattatori con lo stesso contratto nell’oracolo Python e in `runner/load.c`. Quindici appartengono alla libreria C: `fgetc`, `fread`, `fclose`, `strcmp`, `strstr`, `remove`, `memcpy`, `memset`, `strcpy`, `strcat`, `strlen`, `malloc`, `free`, `realloc` e `itoa`. La sedicesima è l’apertura dei file del gioco, 0x00634BB0, che cerca il file nelle directory di installazione con FindFirstFileA. L’adattatore restituisce sempre il SAV passato al programma. `remove`, chiamata dal gioco per i salvataggi iron man, non cancella mai un file e viene conteggiata nel rapporto. Sei chiamate fermano la prova con codice 3: ridisegno di una finestra, seme di un salvataggio iron man, visualizzazione dopo il caricamento, configurazione di più giocatori umani, `fwrite` ed `exit`. Una chiamata indiretta non risolta ferma anch’essa la prova. Nelle due partite nessuna di queste chiamate è stata raggiunta.

La memoria ospite parte dalle sezioni di terranx.exe, con due dati dichiarati che il gioco prepara all’avvio e che l’immagine a freddo non contiene. Il primo è una tabella di etichette vuote, perché il caricamento legge un’etichetta per il nome del file della mappa. Il secondo è un oggetto azzerato per ciascuna delle otto finestre della mappa: il caricamento legge il loro flag di ridisegno senza controllo del puntatore nullo e riempie sei campi dal file. Il percorso ospite è `external.SAV`: un percorso che contiene `multi` attiverebbe il ramo multigiocatore, con una chiamata a un oggetto dell’interfaccia.

### Risultati

`uv run smac load-host --save .mac/reference-saves/*.SAV` e `uv run smac load-android --serial emulator-5580 --save .mac/reference-saves/*.SAV` hanno dato lo stesso esito. Ogni rapporto del programma ARM64 coincide con quello dell’oracolo, comprese le impronte della memoria ospite e dello heap.

| File | Stato | Turno | Anno iniziale | Mission Year | Anno della finestra | Byte letti |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| 2026-12-15-124609.SAV | 0 | 1 | 2100 | 2101 | 2101 | 196.954 di 196.958 |
| prima metà | 4 | 1 | 0 | 2101 | 1 | 98.479 di 98.479 |
| turno +100 | 0 | 101 | 2100 | 2101 | 2201 | 196.954 di 196.958 |
| 2026-12-15-170554.SAV | 0 | 2 | 2100 | 2102 | 2102 | 197.218 di 197.222 |
| prima metà | 4 | 2 | 0 | 2102 | 2 | 98.611 di 98.611 |
| turno +100 | 0 | 102 | 2100 | 2102 | 2202 | 197.218 di 197.222 |

In entrambi i file il giocatore ha indice 1, la difficoltà vale 0 e il nome della fazione è Consciousness. Il risultato atteso dal piano è confermato: Consciousness, 2101 nel primo file e 2102 nel secondo. Il codice 4 è l’errore di lettura che la finestra Load Game distingue da 1, 2, 3 e 5. I quattro byte non letti sono il valore di `timeGetTime` che il salvataggio scrive in coda e che il caricamento usa solo per le partite iron man. In entrambi i file il turno si trova all’offset 0x36C, nel blocco di 0x398 byte letto dall’offset 0x328. La copia con il turno modificato cambia il turno e l’anno della finestra, ma non il Mission Year, che il file conserva in un campo separato. Il nome della difficoltà, Citizen nella prova sotto Wine, viene dalle etichette di alphax.txt e qui non è riprodotto.

### Controlli

Ogni test nuovo fallisce quando si reintroduce il suo difetto:

- `fread` che restituisce il numero di elementi richiesto oltre la fine del file;
- `remove` che cancella un file con il nome del percorso ospite nella directory di lavoro;
- una chiamata indiretta non risolta o una chiamata a `fwrite` che non fermano la prova;
- una memoria ospite troppo corta accettata;
- un controfattuale che modifica una lettura precedente del turno, o una lettura che copre solo parte del campo.

Due mutazioni del C generato, provate su una copia sotto `build/`, sono state respinte. Un `+1` nella somma di 0x005C89B0 cambia solo la riga dell’anno della finestra. Un bit invertito in una scrittura del serializzatore a 0x00945D7C cambia l’impronta della memoria. `compare-host` e `compare-android` hanno dato ancora 16.641 e 46.080 corrispondenze e il rifiuto del controllo negativo.

L’AVD Pixel 8a è stato avviato senza finestra, read-only, senza snapshot, sulla porta 5580, con 2.048 MiB guest, e spento al termine. Le directory remote sotto `/data/local/tmp` sono state rimosse. Non sono state cambiate configurazioni di Wine e il gioco non è stato eseguito.

Misure con /usr/bin/time -l, 1 job ciascuna.

| Esecuzione | Tempo reale | RSS massimo |
| --- | ---: | ---: |
| `smac generate` con pcrecomp già scaricato | 0,79 s | 82.067.456 byte |
| Compilazione del solo `load_lifted.c` per macOS, `-O2` | 0,78 s | 94.420.992 byte |
| `smac load-host`, oracolo e compilazione inclusi | 1,49 s | 95.289.344 byte |
| `smac load-android`, oracolo, NDK e adb inclusi | 6,29 s | 93.323.264 byte |
| Emulatore, avvio, prove e spegnimento | 33,56 s | 3.503.620.096 byte |
| `smac-gate` | 0,80 s | 60.702.720 byte |

### Confini rimasti

- Il ramo dei salvataggi compressi (0x005A67B0 e 0x005A66E0) è tradotto ma non eseguito: entrambi i file hanno il formato 12 senza compressione.
- Le liste del gioco sono vuote all’avvio a freddo, quindi i distruttori chiamati in modo indiretto dal serializzatore non sono eseguiti.
- Restano fuori i rami iron man, multigiocatore e di errore con finestra di messaggio, e le routine dopo `load_daemon` che preparano mappa e interfaccia.
- Il passo 3 del piano parte da questo stato: l’impronta della memoria dopo il caricamento è il riferimento da estendere verso la mappa del 2101.

### Ripresa e confronto con un salvataggio precedente

Nuova esecuzione su macOS dei due riferimenti, comprese le copie troncate e quelle con il turno modificato: sei rapporti coincidenti con l’oracolo. Controlli del repository: 10 test superati. Con un job, load-host ha richiesto 1,52 s e 94.683.136 byte di RSS massimo; il gate 1,32 s e 60.571.648 byte.

Un terzo autosalvataggio già presente nell’installazione ha una disposizione interna precedente. La traccia x86 indipendente legge Gaians, anno 2226. Il controllo che individua nel file i byte del turno si arresta con «no read of the save reached the turn»: in questa revisione il lettore carica il blocco nello stack prima di copiarlo nello stato globale. Verificare anche questo percorso prima di estendere il confronto ai vecchi file.

La traccia di lettura sui due file di riferimento restituisce una mappa con limiti 48 × 48 e 1.152 caselle. La routine originale di visibilità conta 21 caselle conosciute dalla fazione 1. La ricerca dell’unità a (32,20) restituisce l’ID 6, prototipo 2 (Scout Patrol), sulla stessa casella di Alpha Prime. A (31,19) restituisce −1. Nel 2102 appare una quinta base a (8,30), Port Svensgaard. Questi risultati x86 costituiscono i valori attesi per la prossima verifica ARM64.

Verifica da un clone GitHub del branch del caricatore, privo dei prodotti locali: la generazione dall’EXE esterno e i sei confronti su macOS sono riusciti (1 job, confronto 1,52 s, RSS massimo 94.502.912 byte).

Sul file storico dei Gaians, il programma ARM64 e l’oracolo x86 hanno prodotto rapporti identici: turno 126, anno 2226. Tracciando anche la copia dalla memoria temporanea alla variabile del turno, i quattro byte provengono dall’offset 0x50 di quel file. Cambiando in memoria solo il turno a 127 si ottiene l’anno 2227 in entrambi i programmi. Il limite del comando load-host per il file storico riguarda la preparazione del controllo negativo; la prova diretta del caricatore è riuscita. L’offset è una misura su quel file.

## 15 dicembre 2026 — mappa, basi e unità dopo il caricamento

Dopo un caricamento riuscito, l’oracolo x86 e il programma ARM64 stampano tre righe in più, lette dalla memoria ospite caricata. La prima riga dà i limiti della mappa (0x00949870 e 0x00949874). Le altre due danno, per la fazione attiva, le basi e le unità con indice e casella; per le unità anche il prototipo. Indirizzi, dimensioni dei record e limiti degli array vengono da OpenSMACX: `Bases[512]` da 308 byte a 0x0097D040 con il contatore a 0x009A64CC, `Vehs[2049]` da 52 byte a 0x00952828 con il contatore a 0x009A64C8. L’array delle unità termina a 0x0096C85C, dove inizia la variabile successiva già usata nel percorso di caricamento. Un contatore fuori dall’array produce una riga «invalid» senza letture oltre il limite. Un caricamento non riuscito, come la prima metà del file, non stampa il riepilogo. `load-host` e `load-android` mostrano queste righe sotto ogni caso.

Due nuovi test falliscono se si reintroduce il difetto: basi e unità di un’altra fazione incluse, contatore oltre il limite dell’array accettato.

| File | Mappa | Basi proprie | Unità proprie |
| --- | --- | --- | --- |
| 2026-12-15-124609.SAV | 48x48 | 1 su 4: indice 0 a (32,20) | 1 su 12: indice 6 a (32,20), prototipo 2 |
| 2026-12-15-170554.SAV | 48x48 | 1 su 5: indice 0 a (32,20) | 1 su 11: indice 6 a (32,20), prototipo 2 |

I valori coincidono con quelli attesi dalla traccia x86 indipendente in `.mac/research-save/FINDINGS.md`: Alpha Prime a (32,20), Scout Patrol (prototipo 2) con ID 6 sulla stessa casella, 4 basi e 12 unità nel 2101, 5 basi e 11 unità nel 2102. La quinta base del 2102 non appartiene alla fazione attiva. Il gate è passato con 12 test. Su macOS, i rapporti di oracolo e programma coincidono per entrambi i salvataggi e per i loro controlli. Su Android, l’AVD Pixel 8a avviato read-only sulla porta 5580 e poi spento ha dato rapporti identici per il riferimento 2101 e i suoi due controlli. La directory remota è stata rimossa.

Misure con /usr/bin/time -l, 1 job ciascuna: `load-host` 1,38 s e 94.420.992 byte di RSS massimo; `load-android` su un salvataggio 2,79 s e 91.324.416 byte; emulatore 22,64 s e 2.271.985.664 byte.

Conferma finale su Android anche per il 2102: AVD Pixel 8a, turno 2, anno 2102, mappa 48 × 48, base 0 e unità 6 (prototipo 2) a (32,20), su 5 basi e 11 unità totali. Le copie troncata e con turno modificato producono gli stessi rapporti del codice x86. Un job, 1,71 s, RSS massimo 95.338.496 byte.

Punto di ripresa: tradurre la verifica della visibilità a 0x00579840 e la ricerca dell’unità sulla casella a 0x005BFE90. L’oracolo del 2101 dà 21 caselle conosciute, unità 6 a (32,20) e −1 a (31,19). Questi tre valori consentono di verificare la selezione prima di collegarla al tocco sulla mappa Android.

## 15 dicembre 2026 — riferimento x86 per la selezione delle caselle

Una scansione indipendente con le routine originali sui due salvataggi trova 21 caselle conosciute su 1.152 in entrambi i turni. Le caselle occupate da almeno un’unità sono 10 nel 2101 e 11 nel 2102. A (32,20) la ricerca restituisce l’unità 6; a (31,19) restituisce −1. A (3,5) restituisce l’unità 0 anche se la casella è sconosciuta alla fazione attiva: per la futura interfaccia occorre verificare la visibilità prima di mostrare l’unità. I dump locali `.mac/selection-validation/*.original.json` conservano le coordinate, gli ID e l’impronta del rispettivo SAV.

## 15 dicembre 2026 — selezione di caselle con is_known e veh_at

Dopo un caricamento riuscito, l’oracolo x86 e il programma ARM64 eseguono le routine originali `is_known` (0x00579840–0x00579896) e `veh_at` (0x005BFE90–0x005BFF9E). Le due routine sono tradotte con pcrecomp nello stesso file del percorso di caricamento. Le caselle vengono da `--tile X Y` di `load-host` e `load-android`. `is_known` non chiama altre routine. `veh_at` chiama 0x006262F0 e 0x00532A90 solo quando la casella segnala un’unità che nessun record contiene. Questo ramo di errore non è tradotto oltre la chiamata: 0x006262F0, il log dell’errore, ferma la prova. Il flag 0x009B228C, che fa saltare il log, deve valere 0; altrimenti la selezione stampa `selection refused`. Prima di ogni chiamata, il programma scarta le caselle fuori dalla mappa e quelle con X + Y dispari.

Il nuovo test fallisce se una casella con parità errata o fuori dalla mappa arriva al codice ospite.

Risultati sui due salvataggi di riferimento, con la fazione 1: `is_known` vale 1 su 21 delle 1.152 caselle. `veh_at` restituisce 6 a (32,20) e −1 a (31,19), (33,21) e (31,17), caselle conosciute. A (0,0), casella sconosciuta, `is_known` vale 0 e `veh_at` −1. I valori coincidono con quelli della traccia indipendente in `.mac/research-save/FINDINGS.md`. Su macOS e su Android (Pixel 8a, API 36, arm64-v8a, avviato read-only sulla porta 5580 e poi spento), i rapporti di oracolo e programma coincidono per i due file e per i loro controlli. Comandi, impronte degli ingressi e uscita sono in `results/tile-selection.md`.

Misure con /usr/bin/time -l, 1 job ciascuna: `load-host` 2,19 s e 120.078.336 byte di RSS massimo; `load-android` 4,90 s e 94.732.288 byte; emulatore 24,53 s e 2.546.696.192 byte. Le 1.152 chiamate di `is_known` per caso spiegano l’aumento rispetto alla prova precedente.

Limiti rimasti:

- Il ramo di errore di `veh_at` non è stato raggiunto e resta intrappolato.
- Il valore 6 di `veh_at` è il risultato della routine dopo la risalita della pila di unità; con una sola unità sulla casella coincide con il record.
- La fazione è sempre quella attiva del file; `is_known` per le altre fazioni non è esposto.
- Non c’è ancora interfaccia: la selezione è solo da riga di comando.

Verifica esaustiva dal clone separato: tutti i risultati di visibilità e occupazione di macOS e Android corrispondono alla scansione x86 indipendente. Le impronte dei CSV e i conteggi sono nel [dump di selezione](results/tile-selection.md). Un job per prova: macOS 1,79 s, RSS massimo 95.797.248 byte; Android 3,64 s, RSS massimo 101.351.424 byte; emulatore 18,48 s, RSS massimo 1.911.603.200 byte.

Correzione dopo la revisione: il programma nativo rifiutava con codice 2, prima del caricamento, coordinate oltre ±512 che l’oracolo segnalava come `invalid`. Ora entrambi accettano ogni coordinata a 32 bit con segno e stampano `invalid` per quelle fuori dalla mappa. Il programma nativo rileva anche l’overflow di `strtol`. argparse rifiuta i valori fuori dall’intervallo a 32 bit. Il test della selezione copre x = 513 su una mappa 4 × 2. Gate superato. `load-host` sul salvataggio 2101 con le caselle (32,20), (513,1) e (−2147483648,0) dà rapporti identici: `veh_at 6` e due righe `invalid`. Con 2147483648, argparse termina con un errore prima del caricamento.

Conferma Android della correzione dei limiti: sui due file l’interrogazione di (513,0), (−2147483648,0) e (2147483647,0) restituisce `invalid`; nella stessa invocazione (32,20) resta conosciuta con unità 6 e (3,5) sconosciuta con unità 0. Dump locale `.mac/selection-validation/range-android.log`, un job, 3,87 s e RSS massimo 109.068.288 byte.

## 16 dicembre 2026 — integrazione su main e prossima prova Android

Le PR 4, 3, 2 e 1 sono confluite su `main` attraverso merge GitHub, in quest’ordine. Verificata con `git merge-base --is-ancestor` la presenza di tutte e quattro le punte locali nel commit di integrazione `69a52c2`. Gate su quel commit: 13 test superati, 2,07 s, RSS massimo 53.002.240 byte, un job.

Piano per la prossima prova: mostrare su Android le caselle conosciute del salvataggio 2101 e selezionarne una con un tocco. Usare il dump di selezione come riferimento. Prima del codice, scrivere un test sulla conversione del centro di due caselle in righe adiacenti: ignorare lo sfalsamento delle righe selezionerebbe una casella vicina. Verificare poi sull’emulatore che toccando (32,20) si selezioni Scout Patrol e che il tocco su (3,5) lasci nascosta l’unità. Conservare schermata e salvataggio in locale e annotare l’esito nel diario.

## 16 dicembre 2026 — selezione al tocco sul Pixel 8a

Con il visualizzatore del commit `0bcc07a`, Chrome su Android 16 ARM64 ha caricato il CSV 2101 della [scansione verificata](results/tile-selection.md). La pagina ha rilevato una mappa 48 × 48 con 21 caselle conosciute. La legenda locale `units.csv` associa l’ID 6 al nome Scout Patrol identificato in precedenza nel salvataggio. I tocchi sono stati inviati con `adb shell input tap` e il testo è stato riletto dalla pagina dopo ogni tocco.

| Casella | Pixel sul display 1080 × 2400 | Testo osservato | Schermata locale |
| --- | --- | --- | --- |
| (32,20) | (635,1155), dopo scorrimento orizzontale | Casella (32,20): conosciuta, unità 6, Scout Patrol. | `.mac/touch/scout.png` |
| (3,5) | (147,879), mappa riportata a sinistra | Casella (3,5): sconosciuta. | `.mac/touch/unknown.png` |

Dump testuali locali in `.mac/touch/{scout,unknown}.json`. Il browser usa dati esportati dal runner. Il collegamento diretto tra salvataggio, caricatore ARM64 e interfaccia resta il prossimo esperimento.

Controlli: due test Node superati per geometria e visibilità; gate con 13 test superati. Commit con gate: un job, 3,87 s, RSS massimo 60.702.720 byte. Sessione emulatore read-only: un job, 267,54 s, RSS massimo 3.410.722.816 byte. Emulatore e server HTTP arrestati.

## 16 dicembre 2026 — dump IDA prima del collegamento Android

Il [dump con indice e istruzioni di ripresa](results/ida/README.md) contiene 5.347 funzioni, 5.111 globali, 221 importazioni e 109 tipi struttura. Per i 58 ingressi del percorso di interesse sono stati esportati 208 archi di chiamata, 6.963 riferimenti in ingresso e 1.539 blocchi. I due elenchi di riferimenti che raggiungono il limite MCP sono identificati nell’indice. Il manifesto pubblico identifica anche i file della copia privata locale tramite impronta.

Completato il dump con i prototipi IDA dei 58 ingressi, 182 campi dei frame e il manifesto di 7.435 istruzioni archiviate in locale. Per ciascun disassemblato sono stati verificati il conteggio totale comunicato da IDA, il cursore di fine risposta e l’impronta del JSON estratto dallo ZIP.

## 16 dicembre 2026 — mappa prodotta direttamente dal SAV su Android

Il runner ARM64 ora accetta `load guest.bin --map-csv < partita.SAV`. Sul Pixel 8a ha prodotto 1.152 righe di dati per ciascun salvataggio. Entrambi i CSV coincidono byte per byte con le scansioni indipendenti registrate nel [dump di selezione](results/tile-selection.md). Il rapporto ordinario distingue i due stati: da 4 a 5 basi e da 12 a 11 unità, con 21 caselle conosciute in entrambi i turni. Le prime metà dei due SAV sono state rifiutate (status ospite 4), con zero byte di CSV.

Dump locali in `.mac/direct-map/`: CSV dei due turni, rapporti del caricatore e log della verifica. Gate superato con 18 test. Misure con un job per comando: compilazione ARM64 1,84 s e RSS 80.625.664 byte; confronto sul dispositivo 0,59 s e RSS del processo host 9.388.032 byte; gate 3,48 s e RSS 53.690.368 byte; sessione emulatore 159,11 s e RSS 2.760.572.928 byte.

Il runner si invoca dalla shell del dispositivo. Per il prossimo incremento si propone un APK di studio locale con un pulsante Apri salvataggio, il selettore documenti di Android e il visualizzatore già verificato. Il criterio di riuscita è passare da 2101 a 2102 dal selettore e mostrare il nuovo stato senza preparare un CSV sul Mac.

## APK locale — prova di accettazione del selettore

Sul Pixel 8a aprire 2101 e poi 2102 dal selettore documenti, nella stessa sessione. La prima schermata deve mostrare 4 basi e la seconda 5: un risultato precedente rimasto in cache mostrerebbe ancora 4. In entrambi i turni sono attese 21 caselle conosciute e l’unità 6 a (32,20). Annullare la scelta deve conservare la partita corrente; scegliere la prima metà del SAV 2101 deve segnalare il fallimento senza presentare i dati precedenti come appartenenti al file troncato.

## 16 dicembre 2026 — APK verificato sul Pixel 8a

La [prova del selettore Android](results/android-apk.md) è passata con entrambi i salvataggi, con il file dimezzato e con la riapertura di una partita valida dopo l’errore. Verificati anche la selezione dell’unità 6 e il ritorno dal selettore senza cambiare partita. Il caricatore viene eseguito due volte sul dispositivo per produrre il CSV e il rapporto con anno e basi. Il prossimo incremento è risolvere il nome del prototipo dai dati del gioco.

Gate con 18 test superati e due test Node superati. Misure dei run finali con un job per comando: compilazione e firma APK 1,32 s e RSS 164.708.352 byte; prova dal selettore in quattro passi 29,94 s e RSS host 29.573.120 byte; gate 2,09 s e RSS 64.847.872 byte; emulatore read-only 540,36 s e RSS 4.292.755.456 byte. L’emulatore di prova è stato spento.
