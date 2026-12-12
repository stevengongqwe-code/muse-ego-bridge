# Architecture / 架构图

```mermaid
flowchart LR
    subgraph Remote["Remote agent (no Mac shell by design)"]
        A["Atomic drop: inbox/.tmp-name.js -> inbox/name.js"]
        B["Read outbox/name.receipt.json + stdout/stderr"]
    end
    subgraph Mac["User Mac (single user, full user privileges)"]
        LA["LaunchAgent<br/>RunAtLoad + KeepAlive"]
        D["bridge.py daemon<br/>poll 2s, single-instance lock"]
        IN["inbox/ 0700"]
        PR["processing/ (atomic claim)"]
        OUT["outbox/ receipts + capped, redacted output"]
        DONE["done/ (retention cleanup)"]
        CLI["ego-browser CLI (third-party)"]
        EGO["Ego Lite logged-in browser (third-party)"]
        NODE["Node runtime: fs + child_process"]
    end
    A --> IN
    LA --> D
    D -->|"rename = claim"| PR
    D -->|"ego-browser nodejs, process-group timeout"| CLI
    CLI --> EGO
    CLI --> NODE
    D --> OUT
    D --> DONE
    OUT --> B
```

Trust boundary: there is none inside the bridge. Inbox write access equals
arbitrary code execution as the user; browser output is untrusted data and
may carry prompt injection. Hardening here limits accidents, queue abuse,
and credential leakage through logs — it does not isolate tasks.
