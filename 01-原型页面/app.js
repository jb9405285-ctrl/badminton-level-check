const input = document.querySelector("#athlete-name");
const searchButton = document.querySelector("#search-button");
const resultPanel = document.querySelector("#result-panel");
const cardTemplate = document.querySelector("#result-card-template");

function normalizeName(value) {
  return value.replace(/\s+/g, "").trim().toLowerCase();
}

function renderNotice(title, text) {
  resultPanel.innerHTML = `
    <div class="notice-state">
      <p class="notice-title">${title}</p>
      <p class="notice-text">${text}</p>
    </div>
  `;
}

function createResultCard(record) {
  const fragment = cardTemplate.content.cloneNode(true);
  const card = fragment.querySelector(".result-card");
  const name = fragment.querySelector(".result-name");
  const meta = fragment.querySelector(".result-meta");
  const badge = fragment.querySelector(".result-badge");
  const status = fragment.querySelector(".result-status");
  const level = fragment.querySelector(".result-level");
  const gender = fragment.querySelector(".result-gender");
  const issuer = fragment.querySelector(".result-issuer");
  const date = fragment.querySelector(".result-date");
  const sport = fragment.querySelector(".result-sport");
  const certificate = fragment.querySelector(".result-certificate");
  const note = fragment.querySelector(".result-note");
  const source = fragment.querySelector(".result-source");

  name.textContent = record.name;
  meta.textContent = "体教联盟实时查询结果";
  badge.textContent = "实时查询";
  badge.dataset.status = "valid";
  status.textContent = record.status ?? "实时查询";
  level.textContent = record.level || "未返回";
  gender.textContent = record.gender || "未返回";
  issuer.textContent = record.organization || "未返回";
  date.textContent = record.awardDate || "未返回";
  sport.textContent = record.sport || "羽毛球";
  certificate.textContent = record.certificateNo || "未返回";
  note.textContent = "当前结果由本地页面实时请求公开查询接口返回，已经自动限定为羽毛球项目，并按授予时间从近到远排序。";
  source.innerHTML = `公开来源：<a href="${record.sourceUrl}" target="_blank" rel="noreferrer">${record.sourceTitle}</a>`;

  return card;
}

function setSearchEnabled(enabled) {
  searchButton.disabled = !enabled;
  input.disabled = !enabled;
}

async function searchByName() {
  const rawValue = input.value.trim();
  const query = normalizeName(rawValue);

  if (!query) {
    renderNotice("请输入姓名", "当前版本只需要输入运动员姓名，系统会自动查询羽毛球项目结果。");
    input.focus();
    return;
  }

  setSearchEnabled(false);
  renderNotice("正在查询", `正在实时查询“${rawValue}”的羽毛球等级信息，请稍候。`);

  try {
    const response = await fetch(`/api/search?name=${encodeURIComponent(rawValue)}`);

    if (!response.ok) {
      throw new Error(`HTTP ${response.status}`);
    }

    const payload = await response.json();

    if (!payload.ok) {
      throw new Error(payload.message || "实时查询失败");
    }

    if (!payload.results.length) {
      renderNotice(
        "未找到记录",
        payload.hintMessage ||
          `没有查到“${rawValue}”对应的羽毛球等级信息。当前查询结果来自公开接口，可能是该姓名暂无公开记录。`
      );
      return;
    }

    resultPanel.innerHTML = "";
    payload.results.forEach((record) => {
      resultPanel.appendChild(createResultCard(record));
    });
  } catch (error) {
    renderNotice(
      "查询失败",
      "当前没有成功完成实时查询，请确认本地服务正在运行，并稍后再试。"
    );
    console.error(error);
  } finally {
    setSearchEnabled(true);
  }
}

searchButton.addEventListener("click", searchByName);

input.addEventListener("keydown", (event) => {
  if (event.key === "Enter") {
    searchByName();
  }
});

renderNotice("服务已就绪", "输入姓名后即可发起羽毛球实时查询。");
