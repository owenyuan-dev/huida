UPDATE orders
SET previous_status = 'paid',
    status = 'refund_pending'
WHERE order_no = 'ORD-20261205-003';

DELETE FROM approval_tasks
WHERE action_type = 'refund_order'
  AND target_ref = 'ORD-20261205-003';

INSERT INTO approval_tasks (
  department_code,
  thread_id,
  action_type,
  target_ref,
  amount,
  reason,
  policy_citation,
  requester,
  status
) VALUES (
  'ops_dept',
  'e2e-approval-thread',
  'refund_order',
  'ORD-20261205-003',
  389.00,
  'Playwright E2E seed: customer requested refund',
  '售后退款制度（E2E）',
  'admin',
  'pending'
);
