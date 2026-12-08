const workflows = "https://api.github.com/repos/arkhan752/deenflow-ai/actions/workflows/";
const istOffset = 330 * 60000;

async function dispatch(env, workflow, inputs) {
  const token = typeof env.GITHUB_DISPATCH_TOKEN === "string" ? env.GITHUB_DISPATCH_TOKEN.trim() : "";
  if (!token) throw new Error("GITHUB_DISPATCH_TOKEN missing");
  const response = await fetch(workflows + workflow + "/dispatches", {
    method: "POST",
    redirect: "manual",
    headers: {
      Authorization: "Bearer " + token,
      Accept: "application/vnd.github+json",
      "User-Agent": "DeenFlow-Release-Scheduler",
      "Content-Type": "application/json"
    },
    body: JSON.stringify({ref: "main", inputs})
  });
  if (response.status >= 300 && response.status < 400) {
    console.error("GitHub dispatch unexpected redirect: " + workflow + " HTTP " + response.status);
    throw new Error("GitHub dispatch redirect HTTP " + response.status);
  }
  if (!response.ok) {
    console.error("GitHub dispatch failed: " + workflow + " HTTP " + response.status);
    throw new Error("GitHub dispatch HTTP " + response.status);
  }
  console.log("Dispatched " + workflow + " HTTP " + response.status);
}

export default {
  async scheduled(event, env) {
    const now = Date.now();
    const age = now - event.scheduledTime;
    if (!Number.isFinite(age) || age < 0 || age > 10 * 60000) return;
    const local = new Date(event.scheduledTime + istOffset);
    const minute = local.getUTCHours() * 60 + local.getUTCMinutes();
    const date = local.toISOString().slice(0, 10);

    // These three ticks keep the preparation chain independent of delayed Actions schedules.
    if ([15*60+22, 19*60+22, 21*60+22].includes(minute)) {
      const tomorrow = new Date(local.getTime() + 86400000).toISOString().slice(0, 10);
      const post = await env.DB.prepare("SELECT state FROM posts WHERE publish_date=?").bind(tomorrow).first();
      if (!post) return dispatch(env, "phase14-generation.yml", {});
      if (post.state !== "READY") throw new Error("Next release has unexpected state");
      if (minute === 15*60+22) return dispatch(env, "phase21-pilot.yml", {publish:false});
      return;
    }

    const warmup = minute === 7*60+53;
    if (!warmup && (minute < 8*60 || minute >= 12*60)) return;
    const status = await env.DB.prepare(
      "SELECT COUNT(*) AS ready FROM posts p JOIN reservations r ON r.post_id=p.post_id AND r.publish_date=p.publish_date WHERE p.publish_date=? AND p.state='READY' AND NOT EXISTS (SELECT 1 FROM posts WHERE state IN ('PUBLISHING','PUBLISH_UNCERTAIN') OR (publish_date=? AND state='PUBLISHED'))"
    ).bind(date, date).first();
    if (status.ready !== 1) return;
    return dispatch(env, "phase21-pilot.yml", {publish:true, warmup, release_date:date});
  }
};
