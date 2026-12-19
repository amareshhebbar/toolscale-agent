export const REPO = (process.env.NEXT_PUBLIC_REPO_URL || "https://github.com/amareshhebbar/toolscale-agent").replace(/\/$/, "");

export const code = (path: string) => `${REPO}/blob/main/${path}`;
export const tree = (path: string) => `${REPO}/tree/main/${path}`;

export const CODE = {
  registry: tree("apps/api/toolscale/registry"),
  sources: code("specs/sources.yaml"),
  executor: code("apps/api/toolscale/execution/executor.py"),
  paypalAuth: code("apps/api/toolscale/execution/auth.py"),
  router: code("apps/api/toolscale/retrieval/index.py"),
  graph: code("apps/api/toolscale/agent/graph.py"),
  eval: code("apps/api/toolscale/evals/runner.py"),
  evalData: code("eval/datasets/tool_selection.jsonl"),
  metrics: code("apps/api/toolscale/evals/metrics.py"),
};
