# ASHEN OATH — 灰燼誓約

**ASHEN OATH** 是一款以 Django 開發的黑暗奇幻文字冒險 TRPG。玩家將扮演一名失去部分記憶的流浪者，在被灰燼覆蓋的村莊中探索、與 NPC 交談、進行骰子判定，並面對潛藏於鐘塔地下室的危險。

本專案結合 AI 敘事與傳統 TRPG 規則，由 AI 擔任遊戲說書人，負責場景描述與 NPC 對話；遊戲規則、骰子判定、角色數值、物品及戰鬥則由 Python 後端管理，確保遊戲狀態不會因 AI 生成內容而被任意修改。

---

## 遊戲特色

- **AI 遊戲說書人**：透過大型語言模型生成場景敘事與 NPC 對話。
- **角色建立系統**：選擇不同職業，取得對應的初始能力值。
- **D20 骰子判定**：根據角色能力值與難度進行成功或失敗判定。
- **物品與背包系統**：取得及使用道具，影響角色能力與生存狀態。
- **回合制戰鬥**：與怪物進行攻擊、防禦、使用藥水等行動。
- **劇情進度管理**：依照遊戲條件解鎖場景與推進劇情。
- **響應式遊戲介面**：使用 HTML、CSS 與 JavaScript 建立遊戲操作介面。

## 故事背景

天空終年被灰燼覆蓋，村民畏懼午夜的鐘聲，沒有人願意談論鐘塔。

玩家來到灰燼村莊，遇見神祕商人艾德里克（Eldric），並得知一把古老鑰匙遺失在村外廢祠。

為了揭開鐘塔地下室的秘密，玩家必須探索廢祠、取得鑰匙，並面對潛藏其中的空洞骷髏（Hollow Skeleton）。

**本章主要流程：**

1. 在灰燼村莊與商人艾德里克交談。
2. 取得鐘塔與古老鑰匙的相關線索。
3. 前往村外廢祠，進行搜索判定。
4. 取得古老鑰匙。
5. 使用鑰匙進入鐘塔地下室。
6. 與空洞骷髏戰鬥。
7. 擊敗敵人並完成本章。

## 角色職業

| 職業 | 力量 STR | 敏捷 DEX | 智力 INT | HP | SAN |
|---|---:|---:|---:|---:|---:|
| 騎士 Knight | 16 | 10 | 10 | 100 | 80 |
| 盜賊 Rogue | 10 | 16 | 10 | 85 | 90 |
| 秘術師 Arcanist | 8 | 10 | 18 | 70 | 100 |

- HP（Health Points）：生命值。
- SAN（Sanity）：理智值。

## 遊戲規則

### D20 骰子判定

使用 20 面骰（D20）進行行動判定。

能力值修正值：

`Modifier = floor((Ability - 10) / 2)`

判定結果：

| 骰面 | 結果 |
|---|---|
| Natural 20 | 大成功 |
| Natural 1 | 大失敗 |
| 其他結果 | 骰面 + 能力修正值 ≥ DC 即成功 |

DC（Difficulty Class）代表行動所需達成的難度值。

### 戰鬥系統

玩家可以選擇攻擊、防禦、使用藥水或嘗試逃跑。

- 攻擊：使用 D20、力量修正值與武器加成進行判定。
- 防禦：降低受到的傷害。
- 使用藥水：恢復生命值。
- 逃跑：嘗試脫離戰鬥。

### 初始物品

| 物品 | 效果 |
|---|---|
| 治療藥水 | 恢復 30 HP，不超過生命值上限 |
| 鐵劍 | 攻擊判定額外 +2 |
| 古老鑰匙 | 用於開啟鐘塔地下室 |

## 技術架構

| 技術 | 用途 |
|---|---|
| Python | 遊戲邏輯與後端開發 |
| Django | Web Framework、路由、資料庫與 Session 管理 |
| SQLite | 儲存遊戲進度、訊息與物品 |
| HTML | 網頁結構 |
| CSS | 遊戲介面與響應式排版 |
| JavaScript | 前端互動與介面操作 |
| Ollama | 本地端 AI 模型服務 |
| OpenAI API | AI 敘事服務選項 |
| NVIDIA API | AI 敘事服務選項 |

### AI 與遊戲邏輯分工

本專案採用 AI 敘事與後端規則分離的設計。

**AI 說書人負責：**

- 場景與氣氛描述。
- NPC 對話。
- 根據遊戲事件生成敘事內容。

**Python / Django 後端負責：**

- 骰子判定與難度計算。
- 角色 HP、SAN 與能力值。
- 背包及物品效果。
- 戰鬥計算與敵人狀態。
- 劇情條件與遊戲進度。
- 行動是否合法的驗證。

AI 生成的文字不會直接修改遊戲數值或決定遊戲規則，避免模型產生不符合設定的內容而破壞遊戲狀態。

## 專案結構

```text
django_ai_demo/
│
├── ai/
│   ├── providers/
│   │   ├── base.py
│   │   ├── ollama.py
│   │   ├── openai_provider.py
│   │   └── nvidia_provider.py
│   │
│   ├── services/
│   │   ├── assets.py
│   │   ├── combat.py
│   │   ├── content.py
│   │   ├── dice.py
│   │   ├── game_engine.py
│   │   └── game_master.py
│   │
│   ├── static/
│   │   └── ai/
│   │       ├── css/
│   │       ├── js/
│   │       └── images/
│   │
│   ├── templates/
│   │   └── ai/
│   │
│   ├── migrations/
│   ├── models.py
│   ├── forms.py
│   ├── views.py
│   ├── urls.py
│   ├── tests.py
│   └── admin.py
│
├── mysite/
│   ├── settings.py
│   └── urls.py
│
├── manage.py
├── requirements.txt
├── run_mock_tests.py
└── .gitignore
```

## 安裝與執行

### 1. 環境需求

- Python 3.12 或以上版本
- pip
- Git（選用）
- Ollama（使用本地端 AI 模型時）

### 2. Clone 專案

```bash
git clone https://github.com/lulumin3327/django_ai_demo
cd django_ai_demo
```

### 3. 建立虛擬環境

Windows PowerShell：

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```

Linux / macOS：

```bash
python3 -m venv venv
source venv/bin/activate
```

### 4. 安裝套件

```bash
pip install -r requirements.txt
```

### 5. 設定 AI Provider

本專案支援不同的 AI Provider，可依照執行環境選擇。

#### Ollama

安裝並啟動 [Ollama](https://ollama.com/)，下載專案使用的模型：

```bash
ollama pull qwen2.5:0.5b
```

確認模型已經安裝：

```bash
ollama list
```

Ollama 預設 API 位址：

```text
http://127.0.0.1:11434
```

若 Django 與 Ollama 執行於不同電腦，必須另外設定兩台電腦之間的網路連線，並將 Ollama API 位址調整為 Django 能夠存取的位址。

#### OpenAI / NVIDIA

若使用 OpenAI 或 NVIDIA Provider，請依照各 Provider 的程式碼設定對應 API Key。

### 6. 環境變數設定

依照專案設定建立 `.env`，填入需要的 Django 與 AI Provider 環境變數。

**注意：不要將 `.env`、API Key 或 Django Secret Key 上傳至 GitHub。**

### 7. 資料庫遷移

```bash
python manage.py migrate
```

### 8. 啟動開發伺服器

```bash
python manage.py runserver
```

在瀏覽器開啟：

```text
http://127.0.0.1:8000/
```

即可進入遊戲。

## Ollama 遠端連線說明

在目前已驗證的開發環境中，Django 執行於學校 Ubuntu Server，而 Ollama 執行於 Windows 電腦。

由於兩者位於不同電腦，使用 SSH Reverse Tunnel 將 Windows 的 Ollama API 轉接至 Ubuntu 本機端。

目前使用的連線架構：

```text
Windows Computer
└── Ollama API :11434
        │
        │ SSH Reverse Tunnel
        ▼
Ubuntu Server
└── 127.0.0.1:11435
        │
        ▼
Django AI Provider
```

Ubuntu 端可透過以下指令測試連線：

```bash
curl http://127.0.0.1:11435/api/tags
```

若成功回傳模型資訊，代表連線正常。

**注意事項：**

- SSH Tunnel 必須保持執行，Django 才能透過轉接埠連線至 Ollama。
- 若使用學校內部網路，可能需要先連接學校 VPN。
- `11435` 是目前遠端開發環境使用的轉接埠，並非 Ollama 預設埠。
- 這種遠端連線方式並非專案必要條件；若 Django 與 Ollama 位於同一台電腦，可直接使用本機 API 位址。
- 實際 API URL 應依照 Django 與 Ollama 的部署位置設定。

## 執行測試

執行 Django 測試：

```bash
python manage.py test ai
```

執行 AI Provider Mock Tests：

```bash
python run_mock_tests.py
```

檢查 Django 專案：

```bash
python manage.py check
```

檢查 Migration 是否有未建立的變更：

```bash
python manage.py makemigrations --check --dry-run
```

## 開發狀態

目前專案以單人短篇冒險 MVP 為目標，已完成以下核心功能：

- [x] Django 專案與資料庫建置
- [x] AI Provider 與 Registry
- [x] 角色建立與能力值設定
- [x] D20 骰子判定系統
- [x] 物品與背包系統
- [x] 戰鬥與敵人邏輯
- [x] 劇情事件與行動驗證
- [x] AI 說書人與 NPC 敘事
- [x] HTML / CSS / JavaScript 遊戲介面
- [x] 基本自動化測試
- [x] Ollama 本地端模型整合
- [x] Ollama 遠端連線測試

## 專案目標

本專案主要探索如何將生成式 AI 整合至具有明確規則的互動式遊戲中，並透過 Django 管理遊戲狀態與後端邏輯。

希望在保留 TRPG 自由敘事特色的同時，讓 AI 生成內容與遊戲規則各司其職，建立一個可互動、可持續擴充的文字冒險遊戲原型。

---

**ASHEN OATH — Every bell tolls for something forgotten.**