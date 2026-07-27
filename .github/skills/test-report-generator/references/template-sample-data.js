window.REPORT_TEMPLATE_SAMPLE_DATA = {
  meta: {
    sprintId: "SPRINT_ID_SAMPLE",
    projectKey: "PROJECT",
    generatedAt: "YYYY-MM-DD",
    reporter: "REPORTER_NAME",
    jiraBaseUrl: "https://your-jira-host.example.com/browse/"
  },
  stories: [
    { key: "PROJECT-1001", name: "Story A - Authentication", manual: 2, auto: 3, defects: 0, status: { noRun: 0, passed: 5, failed: 0, blocked: 0, na: 0 } },
    { key: "PROJECT-1002", name: "Story B - Master Data", manual: 6, auto: 0, defects: 0, status: { noRun: 6, passed: 0, failed: 0, blocked: 0, na: 0 } },
    { key: "PROJECT-1003", name: "Story C - Export Flow", manual: 1, auto: 5, defects: 1, status: { noRun: 0, passed: 6, failed: 0, blocked: 0, na: 0 } }
  ],
  defects: [
    {
      key: "PROJECT-2001",
      summary: "Generic workflow transition issue",
      status: "Closed",
      severity: "Medium",
      stage: "Unspecified",
      cause: "Security Test",
      reopenCount: 0
    }
  ]
};
