<!-- maws-task-queue -->

## Task Queue

Extension `task-queue` 1.0.0. Phần này không đổi `rule_version`, không đổi class, mode, phase, sandbox hay reviewer của task đơn lẻ.

Khi Product Owner giao nhiều task trong một lần, hoặc gõ `RESUME_TASK_QUEUE`, Cursor đọc `.ai-review/task-queue/spec.md` và chạy `.ai-review/scripts/task-queue.ps1`. Trạng thái nằm ở `.ai-review/queues/`. Không ghi đè thư mục task khác.

Một task có quyền sửa source tại một thời điểm. Reviewer của cùng task có thể chạy song song qua `.ai-review/scripts/invoke-reviewer.ps1`. Không gọi reviewer chỉ để quản lý queue. Không chạy lại item đã `COMPLETED` nếu không có yêu cầu hoặc lý do regression.

`.ai-review/scripts/validate-maws.ps1` vẫn là cổng của task MAWS. Queue không ghi `COMPLETED` khi Quality Gate hoặc Definition of Done chưa đạt.
