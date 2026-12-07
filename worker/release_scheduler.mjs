const dispatchUrl = "https://api.github.com/repos/arkhan752/deenflow-ai/actions/workflows/phase21-pilot.yml/dispatches";

export default {
  async scheduled(event, env) {
    const now = Date.now();
    if (now - event.scheduledTime > 10 * 60 * 1000) return;
    const local = new Date(now + 19800000);
    const date = local.toISOString().slice(0, 10);
    const hour = local.getUTCHours();
    if (hour < 8 || hour >= 12) return;
    const status = await env.DB.prepare(
      "SELECT COUNT(*) AS ready FROM posts p JOIN reservations r ON r.post_id=p.post_id AND r.publish_date=p.publish_date WHERE p.publish_date=? AND p.state='READY' AND NOT EXISTS (SELECT 1 FROM posts WHERE state IN ('PUBLISHING','PUBLISH_UNCERTAIN') OR (publish_date=? AND state='PUBLISHED'))"
    ).bind(date, date).first();
    if (status.ready !== 1) return;
    if (!env.GITHUB_DISPATCH_TOKEN) throw new Error("GITHUB_DISPATCH_TOKEN missing");
    const response = await fetch(dispatchUrl, {
      method: "POST",
      redirect: "error",
      headers: {
        Authorization: "Bearer " + env.GITHUB_DISPATCH_TOKEN,
        Accept: "application/vnd.github+json",
        "User-Agent": "DeenFlow-Release-Scheduler",
        "Content-Type": "application/json"
      },
      body: JSON.stringify({ref: "main", inputs: {publish: true}})
    });
    if (!response.ok) throw new Error("GitHub dispatch HTTP " + response.status);
    console.log("Requested guarded release for " + date);
  }
};
