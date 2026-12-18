UPDATE orders
SET previous_status = '',
    status = 'paid'
WHERE order_no = 'ORD-20261205-003';

DELETE FROM approval_tasks
WHERE action_type = 'refund_order'
  AND target_ref = 'ORD-20261205-003';
