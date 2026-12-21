# personal_schedule（CampusFlow 多角色選課系統）

本專案是一個現代學術極簡風格（Modern Academic Minimalism）的多角色選課系統，支援三角色（學生、老師、管理員）的選課、開課與行政管理，頂部導覽列依角色顯示選單與固定的選課狀態燈號。

## 功能

- 極簡登入卡片（帳號＋密碼＋眼睛圖示顯示/隱藏），登入後依角色導向首頁，路由守衛擋下越權訪問
- 頂部導覽列：共通項（班級課表、教師課表、帳號管理）＋角色選單＋固定選課狀態燈號（綠＝開放、紅＝鎖定）＋右上角身分摘要
- 課號（科目編號）僅管理員「選修課程總覽」可見，學生與老師所有介面一律隱藏
- 所有課表僅顯示「開課成功」（達最低開課門檻）的課程，格子內含課程名稱、授課老師、上課地點
- 共通頁：班級課表（學年/學期/系所/年級/班級五層篩選）、教師課表（四層篩選＋研究室資訊卡＋Office Hour）、帳號管理（僅大頭貼與帳號名稱可改，含變更密碼）
- 學生：首頁儀表板（課表＋總學分＋系上公告＋選課系統狀態＋快速導覽）、選課系統（即時課表互動、空堂點擊加退選、篩選列、衝堂/餘額提示、課程大綱）、停修管理（學分下限管控＋審核狀態）、匿名社群
- 選課防呆：先選先贏、額滿鎖定、衝堂檢查、重複加選阻擋、非選課期間鎖定（403）、學分上限管控
- 老師：授課課表（含選課人數清單）、開課狀態與教學大綱填寫（學生端即時同步）、修課名單、成績與備註登入、上課點名
- 管理員：視覺化儀表板（選課開放/鎖定切換、開課統計、待審停修數）、選修課程總覽 CRUD（含課號、開課門檻、學分 0.5～5.0 錯誤彈窗防呆）、帳號/角色管理、全校選課紀錄與強制加退選、停修審核（核准/駁回）

## 技術

| 專案    | 版本   | 用途                              |
| ------- | ------ | --------------------------------- |
| Python  | 3.14.7 | 程式語言                          |
| Django  | 6.1.2  | 網站框架                          |
| SQLite3 | 內建   | 資料庫（本機檔案 `db.sqlite3`） |

## 測試帳號

以下為測試用假帳號，僅供本機開發與展示使用：

| 帳號型別     | 帳號（Username） | 密碼（Password）   | 說明                         |
| ------------ | ---------------- | ------------------ | ---------------------------- |
| 學生測試帳號 | `stu_41210001`   | `Stu12345`      | 種子資料，張小明           |
| 老師測試帳號 | `t_prof_chen`    | `TChen12345`     | 種子資料，陳大明           |
| 管理員測試帳號 | `admin01`    | `Admin12345`     | 三角色管理後台             |

> **密碼格式規則**：長度需為 8～50 碼，且必須包含至少一個大寫英文字母、一個小寫英文字母與一個數字。

## 本地啟動方式（Windows）

### 事前準備

- 安裝 [Git](https://git-scm.com/download/win)
- 安裝 [Python 3.14.7](https://www.python.org/downloads/windows/)，安裝時請勾選 **Add python.exe to PATH**
- 開啟 PowerShell 或 VS Code 的整合終端機，確認版本：

```powershell
git --version
python --version
```

> 所有指令都請在專案根目錄執行（看得到 `manage.py` 的那一層）。可用 `Get-ChildItem` 確認。

### 1. 取得專案

```powershell
git clone https://github.com/11356042/personal_schedule.git
cd personal_schedule
```

### 2. 建立虛擬環境並安裝依賴套件

```powershell
python -m venv .venv
.venv\Scripts\activate
python -m pip install -r requirements.txt
```

啟用成功後，命令列前面會出現 `(.venv)`。離開虛擬環境請輸入 `deactivate`。

> 每次重新開啟終端機，都要再執行一次 `.venv\Scripts\activate`。

### 3. 資料庫初始化與建立測試資料

`db.sqlite3` 不會被提交到 Git，所以每次重新 Clone 都需要執行：

```powershell
python manage.py check
python manage.py migrate

# 建立測試帳號與課程資料
python manage.py init_test_users
python manage.py init_school_classes
python manage.py seed_courses
```

### 4. 啟動開發伺服器

```powershell
python manage.py runserver
```

看到 `Starting development server at http://127.0.0.1:8000/` 即成功。終端機會被伺服器佔住，這是正常的；按 `Ctrl+C` 停止。若 8000 埠被佔用，可改用 `python manage.py runserver 8080`。

### 5. 開啟瀏覽器

| 頁面         | 網址                             | 說明                         |
| ------------ | -------------------------------- | ---------------------------- |
| 登入頁面     | http://127.0.0.1:8000/login/     | 極簡登入卡片                 |
| 首頁儀表板（學生） | http://127.0.0.1:8000/student/dashboard/ | 課表＋公告＋選課狀態     |
| 班級課表（共通） | http://127.0.0.1:8000/class-schedule/ | 學年/學期/系所/年級/班級篩選 |
| 教師課表（共通） | http://127.0.0.1:8000/teacher-schedule/ | 四層篩選＋Office Hour    |
| 帳號管理     | http://127.0.0.1:8000/account/   | 大頭貼、帳號名稱、變更密碼   |
| 選課系統（學生） | http://127.0.0.1:8000/student/courses/ | 即時課表互動＋課程清單 |
| 停修管理（學生） | http://127.0.0.1:8000/student/withdrawal/ | 停修申請與審核狀態   |
| 匿名社群（學生） | http://127.0.0.1:8000/student/community/ | 學生限定討論區     |
| 授課課表（老師） | http://127.0.0.1:8000/teacher/timetable/ | 課表＋選課人數清單 |
| 我的授課（老師） | http://127.0.0.1:8000/teacher/courses/ | 開課清單＋教學大綱填寫 |
| 上課點名（老師） | http://127.0.0.1:8000/teacher/attendance/ | 出缺勤紀錄         |
| 管理儀表板（管理員） | http://127.0.0.1:8000/admin-panel/ | 選課開關切換＋統計     |

登入成功後：學生前往首頁儀表板、老師前往授課課表、管理員前往管理儀表板。

> **注意**：`/admin/` 為 Django 內建後台，與本系統的管理員角色無關。

## 注意事項

本專案的設定（`DEBUG = True`、固定的 `SECRET_KEY`）僅適用於本機開發與課堂展示。若要公開部署，需要另外處理金鑰保密、`DEBUG`、`ALLOWED_HOSTS`、HTTPS 與資料庫備份。

## 常見問題

| 問題                                                      | 解法                                                                                                   |
| --------------------------------------------------------- | ------------------------------------------------------------------------------------------------------ |
| `python` 不是內部或外部命令                             | Python 安裝時沒勾選 PATH，請重新安裝並勾選 **Add python.exe to PATH**，或改用 `py` 指令        |
| 無法啟用 `.venv`（PowerShell 顯示「已停用指令碼執行」） | 執行 `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`，或改用 CMD 啟用                          |
| `ModuleNotFoundError`                                   | 確認已啟用 `.venv`（命令列前有 `(.venv)`），並已執行 `python -m pip install -r requirements.txt` |
| 找不到 `manage.py`                                      | 目前資料夾不對，用 `Get-Location` 確認位置，再 `cd` 進專案資料夾                                   |
| 登入失敗                                                  | 確認已執行 `init_test_users`，且密碼符合格式規則                                                     |
| 登入後沒有課程資料                                        | 重新執行 `init_school_classes` 與 `seed_courses`                                                |
| 8000 埠被佔用                                             | 改用 `runserver 8080`                                                                                |

## 專案結構

```text
personal_schedule/
├── manage.py          Django 指令入口
├── config/            專案設定與總路由
├── login/             登入、註冊與帳號驗證
├── courses/           課程、選課、三角色功能
├── homepage/          主頁面與班級課表呈現
├── templates/         HTML 模板
├── static/            CSS、JS 與靜態圖片資源
├── requirements.txt   依賴套件清單
└── .gitignore         Git 忽略規則
```

## Git 協作規範

- 一次 commit 只完成一個小目的，訊息格式：`feat:` 新功能、`fix:` 修正、`docs:` 檔案
- 開工前先 `git pull --ff-only`；不要使用 `git push --force`
- 禁止提交：`db.sqlite3`、`.venv/`、密碼、API key、個資
