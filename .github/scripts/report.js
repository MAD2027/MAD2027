// 월간 진행 기록: 지난달의 GitHub 활동을 모아 노션 "작업 기록" 데이터베이스에 페이지 하나로 남긴다.
// .github/workflows/report.yml 에서 actions/github-script 로 불러 쓴다.

const ymd = d => d.toISOString().slice(0, 10);

// 실행 시점 기준 지난달 1일 ~ 말일
function lastMonth(now = new Date()) {
  const start = new Date(Date.UTC(now.getUTCFullYear(), now.getUTCMonth() - 1, 1));
  const end = new Date(Date.UTC(now.getUTCFullYear(), now.getUTCMonth(), 0));
  const label = `${start.getUTCFullYear()}년 ${start.getUTCMonth() + 1}월`;
  return { since: ymd(start), until: ymd(end), title: `📅 월간 리포트 ${label}` };
}

async function collect({ github, context, period }) {
  const repo = `${context.repo.owner}/${context.repo.repo}`;
  const range = `${period.since}..${period.until}`;
  const search = async q =>
    github.paginate(github.rest.search.issuesAndPullRequests, { q: `repo:${repo} ${q}`, per_page: 100 });

  const merged = await search(`is:pr is:merged merged:${range}`);
  const closedIssues = await search(`is:issue is:closed reason:completed closed:${range}`);
  const openPrs = await search('is:pr is:open');

  // 사람별: 병합된 PR 작성자, 완료된 이슈 담당자
  const people = new Map();
  const bump = (login, key) => {
    const p = people.get(login) || { login, prs: 0, issues: 0 };
    p[key] += 1;
    people.set(login, p);
  };
  merged.forEach(pr => bump(pr.user.login, 'prs'));
  closedIssues.forEach(i => (i.assignees || []).forEach(a => bump(a.login, 'issues')));
  const people_ = [...people.values()].sort((a, b) => b.prs + b.issues - (a.prs + a.issues));

  return { period, merged, closedIssues, openPrs, people: people_ };
}

const who = i => (i.assignees && i.assignees.length ? i.assignees : [i.user]).map(u => u.login).join(', ');
const SECTIONS = [
  ['merged', '✅ 병합된 PR'],
  ['closedIssues', '🏁 완료된 이슈'],
  ['openPrs', '👀 열린 PR'],
];

// Actions 실행 화면 요약용
function toMarkdown(data) {
  let md = `## ${data.period.title}\n\n기간: ${data.period.since} ~ ${data.period.until}\n`;
  md += `병합 PR ${data.merged.length} · 완료 이슈 ${data.closedIssues.length} · 열린 PR ${data.openPrs.length} · 참여 ${data.people.length}명\n`;
  for (const [k, title] of SECTIONS) {
    if (!data[k].length) continue;
    md += `\n### ${title}\n${data[k].map(i => `- [#${i.number}](${i.html_url}) ${i.title} - ${who(i)}`).join('\n')}\n`;
  }
  if (data.people.length) {
    md += `\n### 👥 사람별\n${data.people.map(p => `- ${p.login}: 병합 PR ${p.prs}, 완료 이슈 ${p.issues}`).join('\n')}\n`;
  }
  return md;
}

// ── 노션 ─────────────────────────────────────────────────────

const text = (content, link) => ({ type: 'text', text: { content: String(content).slice(0, 1900), link: link ? { url: link } : null } });
const block = (type, rich) => ({ object: 'block', type, [type]: { rich_text: rich } });

function toNotionBlocks(data) {
  const blocks = [];
  for (const [k, title] of SECTIONS) {
    if (!data[k].length) continue;
    blocks.push(block('heading_2', [text(title)]));
    for (const i of data[k]) {
      blocks.push(block('bulleted_list_item', [text(`#${i.number} ${i.title}`, i.html_url), text(` - ${who(i)}`)]));
    }
  }
  if (data.people.length) {
    blocks.push(block('heading_2', [text('사람별')]));
    for (const p of data.people) {
      blocks.push(block('bulleted_list_item', [text(`${p.login}: 병합 PR ${p.prs}, 완료 이슈 ${p.issues}`)]));
    }
  }
  return blocks;
}

async function notion(path, method, token, body) {
  const res = await fetch(`https://api.notion.com/v1/${path}`, {
    method,
    headers: { Authorization: `Bearer ${token}`, 'Notion-Version': '2022-06-28', 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  });
  const json = await res.json();
  if (!res.ok) throw new Error(`Notion API ${res.status}: ${json.message || JSON.stringify(json)}`);
  return json;
}

// 데이터베이스 열: 제목, 유형, 기간, 병합 PR, 완료 이슈, 참여 인원, GitHub 리포트 (열 이름을 바꾸면 여기도 고친다)
async function toNotion({ data, token, databaseId, runUrl }) {
  const properties = {
    제목: { title: [text(data.period.title)] },
    유형: { select: { name: '월간' } },
    기간: { date: { start: data.period.since, end: data.period.until } },
    '병합 PR': { number: data.merged.length },
    '완료 이슈': { number: data.closedIssues.length },
    '참여 인원': { number: data.people.length },
    'GitHub 리포트': { url: runUrl || null },
  };
  const blocks = toNotionBlocks(data);
  // 노션 API 는 한 번에 블록 100개까지 → 나머지는 이어 붙인다
  const page = await notion('pages', 'POST', token, {
    parent: { database_id: databaseId },
    properties,
    children: blocks.slice(0, 100),
  });
  for (let i = 100; i < blocks.length; i += 100) {
    await notion(`blocks/${page.id}/children`, 'PATCH', token, { children: blocks.slice(i, i + 100) });
  }
  return page.url;
}

module.exports = { lastMonth, collect, toMarkdown, toNotionBlocks, toNotion };
