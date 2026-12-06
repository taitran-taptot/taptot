# Definition of Done

Nguồn: `AGENTS.md`. `validate-maws.ps1` từ chối `COMPLETED` khi mục bắt buộc thiếu.

1. Yêu cầu trong acceptance criteria được đáp ứng hoặc ghi rõ phần chưa đạt.
2. Phạm vi thay đổi đúng. REVIEW_ONLY thì không có diff source nghiệp vụ của task.
3. Phase bắt buộc có trong `task-state.yaml`. Phase bỏ qua có lý do.
4. Test bắt buộc đã chạy, hoặc NOT_RUN có lý do.
5. Không còn CONFIRMED_BUG mức Critical hoặc High trong phạm vi nghiệm thu, trừ khi Product Owner nhận rủi ro trong báo cáo.
6. Review độc lập có file kết quả nếu class là H hoặc R, hoặc người dùng yêu cầu review.
7. Lỗi đã sửa có retest. Không sửa thì ghi không áp dụng.
8. Vòng review không vượt `max_review_rounds`.
9. Mọi lời reviewer có exit code. File rỗng không tính là review.
10. `rule_version` của task trùng `AGENTS.md`.
