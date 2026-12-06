# Task Queue

extension: task-queue
extension_version: 1.0.0
rule_version: 1.0.0
rule_token: MAWS-1.0.0-TAPTOT

Đây là extension của MAWS. Master Rule vẫn là `AGENTS.md`. File này không thay class, mode, phase, sandbox, model khóa, hay cách gọi reviewer. Script queue không gọi reviewer và không sửa source nghiệp vụ.

`rule_version` giữ `1.0.0`. Không nâng version khi một task đang chạy vẫn gắn với Master Rule hiện tại.

## Khi nào chạy

Chạy queue khi Product Owner giao nhiều task trong một tin nhắn và yêu cầu làm lần lượt, hoặc gõ `RESUME_TASK_QUEUE`.

Một task MAWS đơn lẻ vẫn đi theo `AGENTS.md` và `.cursor/rules/multi-agent.mdc`. Không đưa task đó vào queue.

## Trạng thái

Mỗi item có một ID `QITEM-NNN` và một trạng thái:

- `PENDING`
- `IN_PROGRESS`
- `REVIEWING`
- `TESTING`
- `WAITING_APPROVAL`
- `COMPLETED`
- `BLOCKED`
- `RATE_LIMITED`
- `FAILED`
- `SKIPPED`

Thư mục queue nằm ở `.ai-review/queues/QUEUE-NNN/`. Không lưu trạng thái queue trong `.ai-review/tasks/`.

`COMPLETED` chỉ được ghi khi cùng lúc có đủ:

- `gates.yaml` với `quality_gate: pass` và `definition_of_done: pass`
- báo cáo item đã có
- acceptance criteria không rỗng
- class `S`: không có thư mục task QA, `validate_maws: not_applicable`
- class `M`, `H`, `R`: đã nối một task MAWS mới và `.ai-review/scripts/validate-maws.ps1` thoát 0

Quality Gate và Definition of Done vẫn là `.ai-review/standards/quality-gates.md` và `.ai-review/standards/definition-of-done.md`.

## Thứ tự

- Giữ đúng thứ tự lúc thêm item.
- Sau `seal`, không thêm và không sắp xếp lại.
- Chỉ một item không ở trạng thái kết thúc tại một thời điểm.
- Item `touches_source: true` không được `IN_PROGRESS` khi đã có item sửa source khác đang mở.
- Reviewer của cùng một item có thể chạy song song. Script gọi từng người vẫn là `.ai-review/scripts/invoke-reviewer.ps1`.
- Dependency chưa `COMPLETED` thì không bắt đầu item phụ thuộc.
- Không gộp nhiều task nếu việc gộp làm mất kiểm thử riêng.
- Không tự mở rộng phạm vi.

`continue_independent` mặc định `false`. Khi `true`, item `FAILED` hoặc `BLOCKED` không chặn item sau nếu item sau không phụ thuộc vào nó. `WAITING_APPROVAL` và `RATE_LIMITED` luôn dừng cả queue.

Item phụ thuộc một dependency `FAILED`, `BLOCKED` hoặc `SKIPPED` chuyển thành `BLOCKED` với lý do `auto:`. Không tự bỏ dependency.

## Chọn AI

Profile nằm ở `.ai-review/task-queue/profiles/`. Cursor chọn một profile. Script điền agent từ profile. Không có profile gọi đủ bốn AI trừ `release`.

| Việc | Profile | Agent | Route trong config.yaml |
| --- | --- | --- | --- |
| Chữ, CSS, giao diện nhỏ | `text_css_small_ui` | Cursor | `simple` |
| UI/UX | `ui_ux` | Cursor, Codex. Claude hoặc Antigravity chỉ khi `-IncludeOptional` có lý do | `functional_test` |
| Kho bài tập và kho kiến thức | `exercise_knowledge` | Cursor, Antigravity, Codex | không thêm route mới |
| Lịch tập và dinh dưỡng | `workout_nutrition_algorithm` | Cursor, Codex, Antigravity. Claude khi task phức tạp và có lý do | `workout_algorithm` hoặc `nutrition_algorithm` (cùng bộ agent) |
| Kiến trúc và bảo mật | `architecture_security` | Cursor, Claude, Codex | `security` |
| Trước release | `release` | Cursor, Codex, Antigravity, Claude | `release` |

Class của item phải trùng class của profile. Việc chữ và CSS vẫn là CLASS S: không gọi reviewer và không tạo thư mục task QA.

Route `architecture` cũ trong config là Cursor và Claude. Queue dùng profile `architecture_security` vì yêu cầu queue gồm cả Codex. Không sửa key `architecture` trong `.ai-review/config.yaml`.

## Việc Cursor làm với từng item

1. Đọc yêu cầu và ghi phạm vi.
2. Kiểm tra dependency.
3. Phân loại bằng `-Action classify`.
4. Chọn profile, không gọi thừa agent.
5. Viết acceptance criteria.
6. Đi phase MAWS tương ứng. CLASS S bỏ phase review và ghi lý do trong checkpoint.
7. Gọi reviewer đúng profile, read-only, qua script có sẵn.
8. Sửa source chỉ khi mode là `SEMI_AUTO` đã được duyệt hoặc `FULL_AUTO` đã được cấp, và chỉ trong `scope-paths.txt`.
9. Chạy test. Ghi `PASS`, `FAIL`, `BLOCKED` hoặc `NOT_RUN`. `NOT_RUN` không phải `PASS`.
10. Đối chiếu Quality Gate và Definition of Done.
11. Ghi báo cáo và trạng thái bằng script queue.
12. Chuyển item sau chỉ khi `-Action next` trả về item đó.

Không hỏi Product Owner giữa các item nếu không vướng quyền, quyết định nghiệp vụ, hoặc rủi ro đã ghi trong Master Rule. Các trường hợp đó là `WAITING_APPROVAL`.

## Context

Không đưa transcript của các item trước vào item mới.

Checkpoint sau mỗi phase quan trọng chỉ gồm:

- Master Rule
- vai trò trong `.ai-review/roles/`
- yêu cầu của item hiện tại
- specification liên quan
- báo cáo của các dependency
- quyết định nghiệp vụ đã xác nhận

Phase checkpoint: `REQUIREMENT_ANALYSIS`, `SOLUTION_DESIGN`, `INDEPENDENT_REVIEW`, `DISCUSSION_AND_VERIFICATION`, `IMPLEMENTATION`, `TESTING`, `INDEPENDENT_RETEST`, `ACCEPTANCE_AND_REPORT`.

## Git

Trước `IN_PROGRESS`, script ghi `git status` vào preflight. Diff lưu riêng theo `scope-paths.txt`. Không có scope thì không ghi full diff.

Script queue chỉ được gọi `git status`, `git diff`, `git rev-parse`. Không add, commit, checkout, reset, clean, merge, push, stash.

Không deploy, không merge main, không đụng database production, không dùng API trả phí.

File đang dirty và không nằm trong scope của item hiện tại thì không sửa.

## Task MAWS

Class `M`, `H`, `R` dùng `.ai-review/scripts/new-task.ps1` khi item bắt đầu, với đúng title của item. Sau đó `-Action link-task`.

`link-task` từ chối mọi `TASK-*` đã tồn tại lúc tạo queue, từ chối task không còn `CREATED`, và từ chối title không khớp. Script không ghi vào `task-state.yaml`.

## Thất bại

`FAILED` cần lý do và evidence. Không ghi item đó là thành công. Dependency chuyển `BLOCKED`. Quyết định nghiệp vụ là `WAITING_APPROVAL`. Hết hạn mức là `RATE_LIMITED`.

`RESUME_TASK_QUEUE` gọi `-Action resume`. Item `COMPLETED` không được đưa lại. `rerun` chỉ khi có lý do regression. `retry` chỉ đưa item `FAILED` về `PENDING` và giữ evidence cũ.

## Báo cáo

Mỗi item có `report.md`. Cả queue có `summary.md` sau `-Action summary`. Summary không kết luận hoàn tất khi còn item khác `COMPLETED` hoặc `SKIPPED`.

## Tích hợp Master Rule

Đoạn sẽ nối vào `AGENTS.md` nằm ở `.ai-review/task-queue/agents-section.md`. Chỉ `.ai-review/scripts/integrate-task-queue.ps1 -Apply` được nối, và chỉ khi không còn task MAWS nào ở trạng thái chưa kết thúc. Lệnh không có `-Apply` chỉ kiểm tra.

Trong lúc có task đang chạy, không sửa `AGENTS.md`, `.ai-review/config.yaml`, `invoke-reviewer.ps1`, `new-task.ps1`, `validate-maws.ps1`.

## Lệnh

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .ai-review/scripts/task-queue.ps1 -Action init -SourceFile request.md
powershell -NoProfile -ExecutionPolicy Bypass -File .ai-review/scripts/task-queue.ps1 -Action add-item -QueueId QUEUE-001 -Title "..." -RequestFile item.md -DependsOn QITEM-001
powershell -NoProfile -ExecutionPolicy Bypass -File .ai-review/scripts/task-queue.ps1 -Action seal -QueueId QUEUE-001
powershell -NoProfile -ExecutionPolicy Bypass -File .ai-review/scripts/task-queue.ps1 -Action classify -QueueId QUEUE-001 -ItemId QITEM-001 -Profile text_css_small_ui -Mode REVIEW_ONLY
powershell -NoProfile -ExecutionPolicy Bypass -File .ai-review/scripts/task-queue.ps1 -Action next -QueueId QUEUE-001
powershell -NoProfile -ExecutionPolicy Bypass -File .ai-review/scripts/task-queue.ps1 -Action resume
powershell -NoProfile -ExecutionPolicy Bypass -File .ai-review/scripts/task-queue.ps1 -SelfTest
powershell -NoProfile -ExecutionPolicy Bypass -File .ai-review/scripts/integrate-task-queue.ps1
```

`-ContinueIndependent` chỉ đặt lúc `init` khi Product Owner cho phép chạy tiếp các item không phụ thuộc sau một item thất bại.
