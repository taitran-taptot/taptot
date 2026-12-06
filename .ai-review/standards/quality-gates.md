# Quality Gate

Nguồn: `AGENTS.md`. Checklist này để đối chiếu, không phải bản rule khác.

- Phase 1: requirement, scope và acceptance criteria có mặt. Quyền và chế độ đã ghi.
- Phase 2: có phương án và phạm vi file khi task sửa code. REVIEW_ONLY ghi lý do bỏ phase.
- Phase 3: mỗi reviewer có file kết quả không rỗng, meta exit code 0, và có `rule_token` của phiên bản task.
- Phase 4: Cursor có phản hồi theo Finding ID, hoặc ghi không còn bất đồng.
- Phase 5: diff nằm trong scope. Không ghi đè thay đổi chưa commit.
- Phase 6: test bắt buộc có PASS, FAIL, BLOCKED hoặc NOT_RUN. NOT_RUN không thành PASS.
- Phase 7: retest trích diff hoặc kết quả chạy khi đã sửa code.
- Phase 8: final report có đủ mục trong `.ai-review/templates/final-report.md` và kết luận GO, CONDITIONAL GO hoặc NO-GO.
