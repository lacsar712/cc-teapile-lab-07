/* 渥堆发酵仓 · 拼配封存 */
(function () {
  const api = "/api/blends";
  const title = "拼配封存";
  let driedSet = [];
  function pinBadge(msg, ok) {
    const b = document.getElementById("blend-corner-badge");
    if (!b) return;
    b.textContent = "拼配席角标：" + msg;
    b.classList.toggle("err", ok === false);
    b.classList.toggle("ok", ok === true);
  }
  async function loadDriedSet() {
    const d = await TP.get("/api/drystores/dried");
    driedSet = d.items || [];
    const box = document.getElementById("dried-set-box");
    if (box) box.textContent = "已干仓集合（立样只认此集合，待干仓在外）：" + (driedSet.join("、") || "（空）");
  }
  async function refresh() {
    const rows = await TP.get(api);
    TP.renderTable(document.getElementById("data-table"), rows.items || [], ["id", "status", "note"]);
    const sum = await TP.get(api + "/summary");
    document.getElementById("summary-box").textContent = JSON.stringify(sum, null, 2);
    await loadDriedSet();
  }
  function bind() {
    TP.wireChrome();
    document.getElementById("btn-refresh").onclick = () => refresh().catch((e) => TP.flash(e, true));
    document.getElementById("action-form").onsubmit = async (e) => {
      e.preventDefault();
      try {
        const fd = new FormData(e.target);
        const body = {};
        fd.forEach((v, k) => { body[k] = v; });
        // 先核仓态：立样页只读已干仓集合，待干仓在外；拼配页只拦未干仓立样。
        if (body.pile_no && driedSet.indexOf(body.pile_no) < 0) {
          pinBadge("未干仓禁立拼配样（" + body.pile_no + " 仓态仍待干仓）", false);
          TP.flash("未干仓禁立拼配样", true);
          return;
        }
        await TP.post(api, body);
        pinBadge("已受理：" + body.pile_no, true);
        TP.flash(title + "已写入", false);
        e.target.reset();
        await refresh();
      } catch (ex) {
        // 拒因钉在拼配席角标（含同批立样只许一条等服务端拒因）。
        pinBadge(ex && ex.message ? ex.message : String(ex), false);
        TP.flash(ex, true);
      }
    };
    document.getElementById("btn-cross").onclick = async () => {
      try {
        const pile = document.getElementById("cross-pile").value.trim();
        const out = await TP.get("/api/gate/snapshot?pile_no=" + encodeURIComponent(pile));
        document.getElementById("cross-out").textContent = JSON.stringify(out, null, 2);
        const readyBox = document.getElementById("readiness-box");
        if (readyBox) TP.renderReadiness(readyBox, out.readiness);
        if (out.seal_evidence && out.seal_evidence.can_seal === false) {
          pinBadge(out.seal_evidence.reason, false);
        }
      } catch (ex) {
        TP.flash(ex, true);
      }
    };
  }
  function start() {
    bind();
    setTimeout(async () => {
      try {
        await TP.boot(title);
        await refresh();
      } catch (e) {
        TP.flash(e, true);
      }
    }, 50);
  }
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", start);
  } else {
    start();
  }
})();
