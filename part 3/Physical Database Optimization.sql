SELECT
    Email,
    Status,
    COUNT(*) AS Subscription_Count
FROM SUBSCRIPTION
GROUP BY Email, Status
ORDER BY Subscription_Count DESC;

EXPLAIN
SELECT
    Sub_Id,
    Plan_Id,
    Start_Date,
    End_Date,
    Status
FROM SUBSCRIPTION
WHERE Email = 'yuchen80@example.com'
  AND Status = 'Active';

CREATE INDEX idx_subscription_email_status
ON SUBSCRIPTION (Email, Status);

SHOW INDEX FROM SUBSCRIPTION;

EXPLAIN
SELECT
    Sub_Id,
    Plan_Id,
    Start_Date,
    End_Date,
    Status
FROM SUBSCRIPTION
WHERE Email = 'yuchen80@example.com'
  AND Status = 'Active';

EXPLAIN
SELECT
    Plan_Id,
    Status,
    COUNT(*) AS Subscription_Count
FROM SUBSCRIPTION
GROUP BY Plan_Id, Status;

CREATE TABLE SUBSCRIPTION_SUMMARY AS
SELECT
    Plan_Id,
    Status,
    COUNT(*) AS Subscription_Count
FROM SUBSCRIPTION
GROUP BY Plan_Id, Status;

SELECT *
FROM SUBSCRIPTION_SUMMARY
ORDER BY Plan_Id, Status;

CREATE UNIQUE INDEX idx_summary_plan_status
ON SUBSCRIPTION_SUMMARY (Plan_Id, Status);

EXPLAIN
SELECT
    Plan_Id,
    Status,
    Subscription_Count
FROM SUBSCRIPTION_SUMMARY;