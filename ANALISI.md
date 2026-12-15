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
