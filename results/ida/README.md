# Esportazione IDA di terranx.exe, 16 dicembre 2026

Il database interrogato via MCP usa indirizzi virtuali assoluti con base 0x00400000. SHA-256 del PE locale: `573fd44cf18392da7cd048e2d8c24a8e130034364f374647e34e79a6c621d6f4`. Per ciascuno dei 58 indirizzi in `scope.csv`, i primi 16 byte letti dal database coincidono con il PE verificato.

`list_funcs.csv`, `list_globals.csv` e `imports.csv` contengono tutte le pagine delle rispettive interrogazioni MCP. `structures.csv` riporta il catalogo dei tipi struttura restituito da IDA, con ordinali e dimensioni. I nomi in questi cataloghi sono quelli del database; gli alias usati nel progetto sono nella colonna `project_label` di `scope.csv`.

Per riprendere dal caricamento, partire da `load_daemon` (0x005A9760). Per la selezione partire da `is_known` (0x00579840) e `veh_at` (0x005BFE90). Cercare l’indirizzo nella prima colonna di `callees.csv` per trovare le chiamate in uscita, oppure in `xrefs.csv` per trovare i riferimenti in ingresso. `blocks.csv` elenca gli intervalli semiaperti e i successori dei blocchi. Le tabelle descrivono l’analisi statica di IDA; per sapere quali percorsi sono stati eseguiti consultare ANALISI.md.

Il campo `more_xrefs` segnala due elenchi limitati ai primi 1.000 riferimenti da MCP: 0x006169A0 e 0x00645470. Per l’elenco completo usare il comando dei riferimenti incrociati di IDA su questi indirizzi.

La copia privata `.mac/ida-20261216/private.zip` raccoglie i componenti del database aperto, il database storico di OpenSMACX e gli export locali precedenti del caricatore, inclusi pseudocodice e grafi. `local-manifest.csv` ne elenca i membri con SHA-256. Verificati CRC dello ZIP e identità dei membri con i file su disco. La riapertura di una copia dei componenti del database attivo resta da provare. Lo script locale di estrazione MCP è `.mac/ida-20261216/capture.py`.

Per le stesse routine, `prototypes.csv` conserva le firme inferite da IDA e `stack.csv` i campi dei frame. Gli offset si riferiscono al frame IDA. L’archivio privato `.mac/ida-20261216/disassembly.zip` contiene una risposta MCP JSON completa per indirizzo, incluse istruzioni e annotazioni restituite da IDA. I conteggi e gli SHA-256 dei singoli JSON sono in `local-disassembly.csv`.
