/*
 * SAJ H2 Expert Card – device settings behind the expert password
 * Part of SAJ H2 Storage HEMS. No third-party libraries.
 *
 * Shows the expert registers (device-only settings: voltages, MPPT, lead-acid,
 * off-grid output, restart). They are writable only after the expert password
 * was entered here (action ampere_modbus.unlock_expert, 15 minutes).
 *
 *   type: custom:saj-expert-card
 */

const EX_VERSION = "1.0.0";
const EX_TEXT = {
  de: {
    pick_desc: "Geräteeinstellungen des Wechselrichters hinter dem Expertenpasswort",
    title: "Experteneinstellungen", intro: "Diese Einstellungen betreffen nur das Gerät. Falsche Werte können den Wechselrichter oder die Batterie stören – nur ändern, wenn du weißt, was der Wert bewirkt.",
    locked: "Gesperrt", unlocked: "Entsperrt – sperrt sich nach 15 Minuten von selbst", password: "Expertenpasswort",
    unlock: "Entsperren", lock: "Sperren", write: "Schreiben", press: "Ausführen", busy: "Bitte warten …",
    done: "Geschrieben", off: "Der Expertenmodus ist aus. Einschalten unter Einstellungen → Geräte & Dienste → SAJ H2 Storage HEMS → Konfigurieren.",
    none: "Keine Experteneinstellungen gefunden.", register: "Register", current: "Aktuell",
  },
  en: {
    pick_desc: "The inverter's device settings behind the expert password",
    title: "Expert settings", intro: "These settings concern only the device. Wrong values can disturb the inverter or the battery – change them only if you know what the value does.",
    locked: "Locked", unlocked: "Unlocked – locks itself after 15 minutes", password: "Expert password",
    unlock: "Unlock", lock: "Lock", write: "Write", press: "Run", busy: "Please wait …",
    done: "Written", off: "Expert mode is off. Switch it on under Settings → Devices & services → SAJ H2 Storage HEMS → Configure.",
    none: "No expert settings found.", register: "Register", current: "Current",
  },
  zh: {
    pick_desc: "受专家密码保护的逆变器设备设置",
    title: "专家设置", intro: "这些设置只涉及设备本身。错误的值可能干扰逆变器或电池——只有在了解其作用时才更改。",
    locked: "已锁定", unlocked: "已解锁——15 分钟后自动锁定", password: "专家密码",
    unlock: "解锁", lock: "锁定", write: "写入", press: "执行", busy: "请稍候……",
    done: "已写入", off: "专家模式已关闭。请在 设置 → 设备与服务 → SAJ H2 Storage HEMS → 配置 中开启。",
    none: "未找到专家设置。", register: "寄存器", current: "当前",
  },
  ja: {
    pick_desc: "エキスパートパスワードで保護されたインバーターの機器設定",
    title: "エキスパート設定", intro: "これらの設定は機器だけに関わります。誤った値はインバーターや蓄電池を乱すことがあります――値の働きを理解している場合のみ変更してください。",
    locked: "ロック中", unlocked: "ロック解除中――15 分後に自動でロック", password: "エキスパートパスワード",
    unlock: "ロック解除", lock: "ロック", write: "書き込み", press: "実行", busy: "お待ちください…",
    done: "書き込みました", off: "エキスパートモードはオフです。設定 → デバイスとサービス → SAJ H2 Storage HEMS → 設定 でオンにしてください。",
    none: "エキスパート設定が見つかりません。", register: "レジスタ", current: "現在値",
  },
};
const EX_LOCALES = { de: "de-DE", en: "en-US", zh: "zh-CN", ja: "ja-JP", nl: "nl-NL" };

function exLang(hass) {
  const code = String(hass?.locale?.language || hass?.language || "en").toLowerCase();
  for (const c of ["de", "zh", "ja", "nl"]) if (code.startsWith(c)) return c;
  return "en";
}
function exEsc(v) {
  return String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
}

class SajExpertCard extends HTMLElement {
  setConfig(config) { this._config = config || {}; if (!this.shadowRoot) this.attachShadow({ mode: "open" }); }
  getCardSize() { return 8; }
  static getStubConfig() { return {}; }

  set hass(hass) {
    this._hass = hass;
    const sig = this._entities().map((s) => `${s.entity_id}=${s.state}:${s.attributes.writable_now}`).join("|");
    if (sig !== this._sig) { this._sig = sig; this._render(); }
  }

  _lang() { return exLang(this._hass); }
  _t(k) { const l = this._lang(); return (EX_TEXT[l] || {})[k] ?? EX_TEXT.en[k] ?? k; }

  /** Expert-tier entities of the integration (number, select, button). */
  _entities() {
    return Object.values(this._hass?.states || {})
      .filter((s) => s.attributes?.tier === "expert" && /^(number|select|button)\./.test(s.entity_id))
      .sort((a, b) => String(a.attributes.register).localeCompare(String(b.attributes.register)));
  }

  _render() {
    if (!this.shadowRoot || !this._hass) return;
    const list = this._entities();
    const unlocked = list.some((s) => s.attributes.writable_now === true);
    const expertOn = list.length > 0;
    let body = "";
    if (!expertOn) {
      body = `<p class="note">${exEsc(this._t("off"))}</p>`;
    } else if (!unlocked) {
      body = `<form class="unlock" autocomplete="off">
          <label for="pw">${exEsc(this._t("password"))}</label>
          <input id="pw" type="password" autocomplete="current-password" required minlength="8">
          <button type="submit">${exEsc(this._t("unlock"))}</button>
        </form>`;
    } else {
      const rows = list.map((s) => {
        const a = s.attributes;
        const name = a.friendly_name || s.entity_id;
        const dom = s.entity_id.split(".")[0];
        let input = "";
        if (dom === "number") {
          input = `<input type="number" data-id="${exEsc(s.entity_id)}" value="${exEsc(s.state)}" min="${exEsc(a.min)}" max="${exEsc(a.max)}" step="${exEsc(a.step || "any")}" aria-label="${exEsc(name)}">
            <button data-act="number" data-id="${exEsc(s.entity_id)}">${exEsc(this._t("write"))}</button>`;
        } else if (dom === "select") {
          input = `<select data-id="${exEsc(s.entity_id)}" aria-label="${exEsc(name)}">${(a.options || []).map((o) => `<option ${o === s.state ? "selected" : ""}>${exEsc(o)}</option>`).join("")}</select>
            <button data-act="select" data-id="${exEsc(s.entity_id)}">${exEsc(this._t("write"))}</button>`;
        } else {
          input = `<button data-act="button" data-id="${exEsc(s.entity_id)}">${exEsc(this._t("press"))}</button>`;
        }
        return `<li><div class="nm"><b>${exEsc(name)}</b><small>${exEsc(this._t("register"))} ${exEsc(a.register)} · ${exEsc(this._t("current"))}: ${exEsc(s.state)} ${exEsc(a.unit_of_measurement || "")}</small>${a.description ? `<small>${exEsc(a.description)}</small>` : ""}</div><div class="in">${input}</div></li>`;
      }).join("");
      body = `<div class="bar"><span class="ok">${exEsc(this._t("unlocked"))}</span><button data-act="lock">${exEsc(this._t("lock"))}</button></div>
        <ul class="rows">${rows || `<li>${exEsc(this._t("none"))}</li>`}</ul>`;
    }
    this.shadowRoot.innerHTML = `<ha-card>
      <div class="head"><span class="title">${exEsc(this._config.title || this._t("title"))}</span>
        <span class="pill ${unlocked ? "on" : ""}">${exEsc(unlocked ? this._t("unlocked").split("–")[0].trim() : this._t("locked"))}</span></div>
      <p class="intro">${exEsc(this._t("intro"))}</p>
      ${body}
      <div class="msg" role="status" aria-live="polite">${exEsc(this._msg || "")}</div>
    </ha-card>${this._style()}`;
    this._bind();
  }

  _bind() {
    const root = this.shadowRoot;
    const form = root.querySelector("form.unlock");
    if (form) form.addEventListener("submit", (ev) => {
      ev.preventDefault();
      const pw = root.getElementById("pw").value;
      this._call("unlock_expert", { password: pw });
    });
    root.querySelectorAll("button[data-act]").forEach((b) => b.addEventListener("click", () => {
      const id = b.dataset.id, act = b.dataset.act;
      if (act === "lock") return this._call("lock_expert", {});
      if (act === "number") {
        const v = Number(root.querySelector(`input[data-id="${id}"]`).value);
        return this._svc("number", "set_value", { entity_id: id, value: v });
      }
      if (act === "select") {
        const v = root.querySelector(`select[data-id="${id}"]`).value;
        return this._svc("select", "select_option", { entity_id: id, option: v });
      }
      return this._svc("button", "press", { entity_id: id });
    }));
  }

  async _call(service, data) { return this._svc("ampere_modbus", service, data); }
  async _svc(domain, service, data) {
    this._msg = this._t("busy"); this._sig = null; this._render();
    try {
      await this._hass.callService(domain, service, data);
      this._msg = domain === "ampere_modbus" ? "" : this._t("done");
    } catch (e) {
      this._msg = e?.message || String(e);
    }
    this._sig = null; this._render();
  }

  _style() {
    return `<style>
      ha-card { font-size: 16px; line-height: 1.4; padding-bottom: 8px; }
      .head { display: flex; justify-content: space-between; align-items: center; padding: 16px 18px 4px; gap: 10px; }
      .title { font-size: 20px; font-weight: 600; }
      .pill { font-size: 13px; padding: 3px 10px; border-radius: 999px; background: var(--secondary-background-color, rgba(127,127,127,.12)); }
      .pill.on { background: color-mix(in srgb, var(--warning-color, #ffa600) 22%, transparent); }
      .intro, .note { padding: 0 18px; color: var(--secondary-text-color); font-size: 15px; }
      form.unlock { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; padding: 6px 18px 8px; }
      form.unlock label { width: 100%; font-size: 15px; }
      input, select { font: inherit; padding: 8px 10px; border-radius: 8px; border: 1px solid var(--divider-color, #ccc);
        background: var(--card-background-color, #fff); color: var(--primary-text-color); min-height: 44px; box-sizing: border-box; }
      input[type=password] { flex: 1 1 200px; }
      input[type=number] { width: 120px; }
      button { font: inherit; min-height: 44px; padding: 0 16px; border-radius: 10px; border: none; cursor: pointer;
        background: var(--primary-color, #03a9f4); color: var(--text-primary-color, #fff); }
      button:focus-visible, input:focus-visible, select:focus-visible { outline: 3px solid var(--primary-color); outline-offset: 2px; }
      .bar { display: flex; justify-content: space-between; align-items: center; gap: 8px; padding: 4px 18px 8px; flex-wrap: wrap; }
      .ok { color: var(--warning-color, #b26a00); font-size: 15px; }
      .rows { list-style: none; margin: 0; padding: 0 18px; }
      .rows li { display: flex; flex-wrap: wrap; justify-content: space-between; gap: 8px 12px; padding: 10px 0; border-top: 1px solid var(--divider-color, rgba(127,127,127,.2)); }
      .nm { display: flex; flex-direction: column; min-width: 180px; flex: 1 1 220px; }
      .nm small { color: var(--secondary-text-color); font-size: 13px; }
      .in { display: flex; gap: 8px; align-items: center; flex-wrap: wrap; }
      .msg { padding: 4px 18px; font-size: 15px; color: var(--secondary-text-color); min-height: 1.4em; }
    </style>`;
  }
}

customElements.define("saj-expert-card", SajExpertCard);
window.customCards = window.customCards || [];
window.customCards.push({ type: "saj-expert-card", name: "SAJ H2 Expert", description: EX_TEXT.en.pick_desc });
