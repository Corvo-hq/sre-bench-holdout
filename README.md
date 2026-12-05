# K656 正式題庫

本庫包含正式、試跑與健康對照的候選參數，另按每種故障保留 4 組替補。案號、種子、入選參數組合與評分資料供控制面及評分者使用。受測代理執行環境須隔離本庫及 GitHub 權限。

控制面以 `suite.json` 的參數重跑，評分者以 `gold.evidence_selectors` 對照同案不可變快照取得實際 evidence ID。每個 selector 路徑要求故障探針與業務 SLO 的獨立證據。現場 qualification 通過後才鎖事件窗口、映像 digest 與證據鏈。候選題庫目前的 qualification 為 pending。

現有案號、種子及入選參數仍以公開目錄的 `73501c5` 抽樣。先用 `git -C /path/to/sre-bench show 73501c5:catalog/mechanisms.json` 將該版目錄寫入 `/path/to/selection-catalog.json`，再核對題庫數量、變體覆蓋、split 隔離及重算一致性。

```sh
python3 generate.py /path/to/sre-bench/catalog/mechanisms.json \
  --selection-catalog /path/to/selection-catalog.json --check
```

`selection_catalog_sha256` 鎖定抽樣目錄。`catalog_sha256` 鎖定現行評分條件和映像正常流量驗證所依據的目錄。更新現行目錄時仍會查核原本選中的變體是否受支援。
