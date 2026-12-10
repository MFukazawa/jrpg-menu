import { View, div, image, PathBuilder, Background } from "gpui-kit";
import { h_flex, v_flex } from "gpui-base";
import {
  agents,
  spaces,
  panes,
  props,
  run,
  closeOverlay,
  playSound,
  checking,
  shared,
  setShared,
  exec,
  appHome,
  window as appWindow,
} from "herdr";

const HOME = "mods/jrpg-menu";
const FONT = "Press Start 2P";
const BOSSES = 39;
const WHITE = "#f8f8f8";
const DIM = "#a8a8d0";
const CYAN = "#78e0f8";
const STATUS = {
  working: ["Working", "#78e088"],
  blocked: ["Blocked!", "#f87868"],
  done: ["Done", "#f8d858"],
  idle: ["Idle", "#b8b8d8"],
};
const ROW = 84;
const SIDE_ROW = 96;
const PARTY_ROWS = 6;
const CMD_ROW = 32;
const LIST_ROW = 28;

const COMMANDS = [
  ["Agents", null],
  ["Reviews", () => panel("reviews")],
  ["My Work", () => panel("mywork")],
  ["Tent", "tent"],
  ["New Tab", () => run("tab.new", {})],
  ["Split", () => run("pane.split", { direction: "right" })],
  ["Zoom", () => run("pane.zoom", {})],
  ["Palette", () => run("app.palette", {})],
  ["Config", () => run("app.settings", {})],
];

const TIPS = {
  LV: "Level: 1 + times this session's context was compacted",
  HP: "Context left / context window, in thousands of tokens",
  ST: "Status, and time since it last changed\nSleep: idle 30m+. Slow: one turn running 10m+. Confuse: 3+ of the last 8 tool calls failed",
  Time: "Current time",
  Steps: "Turns taken by every agent in the party",
  GP: "Today's spend at API prices, in US dollars, across every Claude session",
};
const HEROES = 6;
const fatal = (m) => !!m && m.hp < m.max / 8;
const SLEEP_AFTER = 1800000;
const SLOW_AFTER = 600000;
const POISON = "#98e070";
const cast = new Map();

function hero(address) {
  const live = new Set(agents().map((a) => a.address));
  for (const known of cast.keys()) if (!live.has(known)) cast.delete(known);
  if (!cast.has(address)) {
    const h = Math.floor(Math.random() * HEROES);
    const used = new Set(cast.values());
    const order = Array.from({ length: HEROES }, (_, i) => (h + i) % HEROES);
    cast.set(address, order.find((slot) => !used.has(slot)) ?? order[0]);
  }
  return cast.get(address);
}

function panel(id) {
  setShared(`jrpg-menu.refresh.${id}`, Date.now());
  run("layout.toggle", { id });
}

function pull(terminals, place, cx) {
  if (!terminals.length) return sfx("error");
  sfx("confirm");
  for (const terminal of terminals) run("terminal.park", { terminal });
  cx.timer.after(350, () => {
    for (const terminal of terminals) run("terminal.keep", { terminal, place });
  });
}

const sfx = (name) => {
  if (!checking()) playSound(`${HOME}/sfx/${name}.mp3`);
};
const clip = (s, n) => {
  const t = String(s ?? "");
  return t.length > n ? `${t.slice(0, n - 1)}…` : t;
};
const pad2 = (n) => String(n).padStart(2, "0");
const clock = (d) => `${pad2(d.getHours())}:${pad2(d.getMinutes())}`;
const elapsed = (since, now) => {
  if (!since) return "--:--";
  const m = Math.max(0, Math.floor((now - since) / 60000));
  return `${pad2(Math.floor(m / 60))}:${pad2(m % 60)}`;
};

const rect = () =>
  PathBuilder.fill()
    .move_to("0%", "0%")
    .line_to("100%", "0%")
    .line_to("100%", "100%")
    .line_to("0%", "100%")
    .close()
    .build();
const edge = (inset, width, color, radius) =>
  div()
    .absolute()
    .top(inset)
    .left(inset)
    .right(inset)
    .bottom(inset)
    .rounded(radius)
    .border(width)
    .border_color(color);

function win(content) {
  return div()
    .relative()
    .child(
      div()
        .absolute()
        .top(3)
        .left(3)
        .right(3)
        .bottom(3)
        .child(
          globalThis.window
            .paint_path(
              rect(),
              Background.linear_gradient(180, "#6060e0", "#000058"),
            )
            .absolute()
            .top(0)
            .left(0)
            .size_full(),
        ),
    )
    .child(edge(0, 1, "#101030", 8))
    .child(edge(1, 3, "#f4f4f4", 7))
    .child(edge(4, 1, "#6c6c94", 4))
    .child(content);
}

function txt(s, size = 14, color = WHITE) {
  const text = String(s ?? "");
  const off = size >= 14 ? 2 : 1;
  return div()
    .relative()
    .flex_none()
    .font_family(FONT)
    .text_size(size)
    .line_height(1.3)
    .whitespace_nowrap()
    .child(
      div().absolute().left(off).top(off).text_color("#000020").child(text),
    )
    .child(div().relative().text_color(color).child(text));
}

const hand = () => image(`${HOME}/art/cursor.png`).w(32).h(20).flex_none();

function cursor(id, top, state, left = 10) {
  if (state === "off") return div();
  let h = hand().absolute().top(0);
  h =
    state === "held"
      ? h.left(0).loop("opacity", { from: 0.15, to: 1, period: 260 })
      : h.loop("left", { from: 0, to: 4, period: 520 });
  return div()
    .id(id)
    .absolute()
    .left(left)
    .top(top)
    .w(40)
    .h(20)
    .transition("top", { duration: 70, easing: "ease-out" })
    .child(h);
}

class Bar {
  init(_p, cx) {
    this.now = new Date();
    cx.timer.every(20000, (cx) => {
      this.now = new Date();
      cx.notify();
    });
  }

  render() {
    const space = spaces().find((s) => s.active);
    const w = appWindow();
    const mac = (w?.platform ?? "macos") === "macos" && !w?.fullscreen;
    const stop = (el) =>
      el.on_mouse_down("left", (_e, cx) => cx.stop_propagation());
    const tabs = (space?.tabs ?? [])
      .filter((t) => !t.settled || t.active)
      .map((t) =>
        stop(
          h_flex()
            .id(`tab-${t.id}`)
            .relative()
            .flex_none()
            .h(34)
            .w(88)
            .items_center()
            .justify_center()
            .cursor_pointer()
            .rounded(4)
            .bg(t.active ? "#ffffff20" : "#00000030")
            .hover((s) => s.bg("#ffffff38"))
            .on_click(() => {
              sfx("move");
              run("tab.select", { id: t.id });
            })
            .tooltip(`${t.name}\nRight-click: pull into a split (Shift: below). Middle-click: close`)
            .on_mouse_down("middle", (_e, cx) => {
              cx.stop_propagation();
              sfx("cancel");
              run("tab.close", { id: t.id });
            })
            .on_mouse_down("right", (e, cx) => {
              cx.stop_propagation();
              const terminals = t.active ? [] : panes().filter((x) => x.tab === t.id && x.terminal).map((x) => x.terminal);
              pull(terminals, e.modifiers?.shift ? "down" : "right", cx);
            })
            .when(t.active, (el) =>
              el.child(image(`${HOME}/art/cursor.png`).w(22).h(14).absolute().left(4).top(10)),
            )
            .child(
              image(`${HOME}/art/boss-${[...t.id].reduce((h, c) => (h * 31 + c.charCodeAt(0)) >>> 0, 0) % BOSSES}.png`)
                .size(30)
                .flex_none()
                .opacity(t.active ? 1 : 0.7),
            ),
        ),
      );
    return win(
      h_flex()
        .relative()
        .size_full()
        .pl(mac ? 84 : 14)
        .pr(14)
        .gap(12)
        .items_center()
        .child(txt(clip(space?.name ?? "No space", 18), 12, CYAN))
        .child(
          h_flex()
            .flex_1()
            .min_w(0)
            .gap(4)
            .items_center()
            .overflow_hidden()
            .children(tabs),
        )
        .child(
          stop(
            h_flex()
              .id("menu-button")
              .flex_none()
              .h(28)
              .px(8)
              .items_center()
              .cursor_pointer()
              .rounded(4)
              .hover((s) => s.bg("#ffffff18"))
              .on_click(() => run("mod.open", { name: "jrpg-menu" }))
              .child(txt("Menu", 10)),
          ),
        )
        .child(txt(clock(this.now), 12)),
    ).size_full();
  }
}

class Menu {
  init(p, cx) {
    this.side = p.role === "side";
    this.cmds = this.side ? COMMANDS.slice(1) : COMMANDS;
    this.col = this.side ? "party" : "cmd";
    this.ci = 0;
    this.pi = Math.max(
      0,
      agents().findIndex((a) => a.focused),
    );
    this.shown = this.side;
    this.closing = false;
    this.models = {};
    const lookup = (cx) => {
      if (checking() || appWindow()?.visible === false) return;
      cx.spawn(async (cx) => {
        try {
          const r = await exec("python3", [`${appHome()}/${HOME}/model.py`], { timeout: 20000 });
          const d = JSON.parse(r.stdout || "{}");
          this.models = d.agents ?? {};
          this.gp = d.gp;
          cx.notify();
        } catch {}
      });
    };
    lookup(cx);
    const purse = (cx) => {
      if (checking() || appWindow()?.visible === false) return;
      cx.spawn(async (cx) => {
        try {
          const r = await exec("python3", [`${appHome()}/${HOME}/reviews.py`, "mine"], { timeout: 40000 });
          const d = JSON.parse(r.stdout || "{}");
          if (!d.error) this.prs = d.prs ?? [];
          cx.notify();
        } catch {}
      });
    };
    purse(cx);
    cx.timer.every(300000, purse);
    let known = "";
    let ticks = 0;
    cx.timer.every(2000, (cx) => {
      const now = agents().map((a) => a.address).join();
      ticks += 1;
      if (now === known && ticks % 8) return;
      known = now;
      lookup(cx);
    });
    this.now = new Date();
    this.handle = cx.focus_handle();
    if (!this.side) {
      this.handle.focus();
      sfx("open");
      cx.timer.after(30, (cx) => {
        this.shown = true;
        this.handle.focus();
        cx.notify();
      });
    }
    cx.timer.every(20000, (cx) => {
      this.now = new Date();
      cx.notify();
    });
  }

  close() {
    if (!this.closing && !this.side) sfx("cancel");
  }

  leave(sound, then) {
    this.closing = true;
    sfx(sound);
    const id = props()?.overlay;
    if (id) closeOverlay(id);
    then?.();
  }

  move(by) {
    const party = this.col === "party";
    const n = party ? agents().length : this.cmds.length;
    if (!n) return;
    const next = ((party ? this.pi : this.ci) + by + n) % n;
    if (party) this.pi = next;
    else this.ci = next;
    sfx("move");
  }

  confirm() {
    if (this.col === "party") {
      const a = agents()[this.pi];
      if (!a) return sfx("error");
      if (this.tent) {
        if (!this.models[a.address] || a.status === "working") return sfx("error");
        this.tent = false;
        this.col = "cmd";
        setShared(`jrpg-menu.tent.${a.address}`, { lv: this.models[a.address].lv, until: Date.now() + 600000 });
        return this.leave("done", () => exec("hc", ["send", a.address, "/compact"]));
      }
      return this.leave("confirm", () =>
        run("agent.focus", { terminal: a.address }),
      );
    }
    const action = this.cmds[this.ci][1];
    this.tent = action === "tent";
    if (action && !this.tent) return this.leave("confirm", action);
    if (!agents().length) return sfx("error");
    this.col = "party";
    this.pi = Math.min(this.pi, agents().length - 1);
    sfx("confirm");
  }

  back() {
    if (this.col === "party") {
      this.col = "cmd";
      this.tent = false;
      return sfx("cancel");
    }
    this.leave("cancel");
  }

  key(e, cx) {
    const k = e.key;
    if (k === "up" || k === "k") this.move(-1);
    else if (k === "down" || k === "j") this.move(1);
    else if (k === "enter" || k === "space" || k === "right" || k === "l")
      this.confirm();
    else if (k === "escape" || k === "backspace" || k === "left" || k === "h")
      this.back();
    else return;
    cx.stop_propagation();
    cx.notify();
  }

  ailments(a) {
    const m = this.models[a.address];
    const t = this.now.getTime() - (a.since ?? this.now.getTime());
    const pr = m?.branch && (this.prs ?? []).find((p) => p.branch === m.branch && p.ci === "fail");
    return {
      poison: pr ? `Poison: CI is failing on #${pr.number} (${m.branch})` : null,
      sleep: (a.status === "idle" || a.status === "done") && t > SLEEP_AFTER,
      slow: a.status === "working" && t > SLOW_AFTER,
      confuse: (m?.errors ?? 0) >= 3,
    };
  }

  portrait(a, ail) {
    const fx = (name, top, left = 12) => image(`${HOME}/art/fx-${name}.gif`).absolute().left(left).top(top).size(48);
    return this.pose(a, ail)
      .when(ail.sleep, (el) => el.child(fx("sleep", -8, 36)))
      .when(!!ail.poison, (el) => el.child(fx("poison", 18)))
      .when(ail.confuse, (el) => el.child(fx("confuse", -14)));
  }

  pose(a, ail) {
    const h = hero(a.address);
    const art = (pose) => image(`${HOME}/art/hero-${h}-${pose}.png`).absolute().left(0).top(0).size(72);
    const stage = div().relative().flex_none().size(72);
    const swap = (first, second, period) =>
      stage
        .child(art(second).loop("opacity", { from: 7, to: -6, period, easing: "linear" }))
        .child(art(first).loop("opacity", { from: -6, to: 7, period, easing: "linear" }));
    const tent = shared(`jrpg-menu.tent.${a.address}`);
    if (tent && (this.models[a.address]?.lv ?? 0) <= tent.lv && Date.now() < tent.until) return stage.child(art("tent"));
    if (a.status === "blocked") return stage.child(art("ko"));
    if (fatal(this.models[a.address])) return stage.child(art("weak"));
    if (ail.sleep) return stage.child(art("stand"));
    if (a.status === "done") return swap("stand", "up", 640);
    if (a.status === "working") {
      const beat = ail.slow ? 3 : 1;
      return stage
        .child(art("walk2").loop("opacity", { from: -1000, to: 1000, period: 280 * beat, easing: "linear" }))
        .child(art("walk").loop("opacity", { from: 1000, to: -3000, period: 560 * beat, easing: "linear" }))
        .child(art("walk3").loop("opacity", { from: -3000, to: 1000, period: 560 * beat, easing: "linear" }));
    }
    return stage.child(art("stand"));
  }

  stats(a, size, status, time) {
    const m = this.models[a.address];
    const label = (t) => txt(t, size, CYAN).w(size * 3);
    const line = (name, ...values) =>
      h_flex().id(`${a.address}-${name}`).items_center().tooltip(TIPS[name]).child(label(name)).children(values);
    const rows = [];
    if (m) {
      const max = String(Math.round(m.max / 1000));
      const width = Math.max(max.length, String(m.lv).length);
      const num = (v, color) => h_flex().w(size * width).justify_end().child(txt(v, size, color));
      const color = fatal(m) ? "#f8d858" : WHITE;
      rows.push(line("LV", num(m.lv)));
      rows.push(line("HP", num(Math.round(m.hp / 1000), color), txt(`/${max}`, size, color)));
    }
    rows.push(line("ST", h_flex().gap(size).child(status).child(time)));
    return v_flex().pl(size * 2).gap(Math.round(size / 3)).children(rows);
  }

  member(a, i) {
    const ail = this.ailments(a);
    let [word, color] = STATUS[a.status] ?? STATUS.idle;
    if (ail.slow) [word, color] = ["Slow", "#f8a058"];
    if (ail.sleep) [word, color] = ["Sleep", "#a8a8f8"];
    const model = this.models[a.address]?.model ?? a.program?.name ?? "Agent";
    const name = a.pane_name || a.title || a.tab_name || a.program?.name;
    let status = txt(word, this.side ? 10 : 12, color);
    if (a.status === "blocked") status = status.loop("opacity", { from: 0.3, to: 1, period: 520 });
    const time = txt(elapsed(a.since, this.now.getTime()), this.side ? 10 : 12);
    const row = h_flex()
      .id(`member-${a.address}`)
      .h(this.side ? SIDE_ROW : ROW)
      .pl(this.side ? 30 : 58)
      .pr(this.side ? 4 : 16)
      .gap(this.side ? 10 : 14)
      .items_center()
      .cursor_pointer()
      .on_hover((over, cx) => {
        if (!over || (this.col === "party" && this.pi === i)) return;
        this.col = "party";
        this.pi = i;
        sfx("move");
        cx.notify();
      })
      .on_click((_e, cx) => {
        this.col = "party";
        this.pi = i;
        this.confirm();
        cx.notify();
      })
      .on_mouse_down("right", (e, cx) => {
        cx.stop_propagation();
        const here = spaces().find((x) => x.active)?.tabs.find((x) => x.active)?.id;
        if (a.tab !== here) return pull([a.address], e.modifiers?.shift ? "down" : "right", cx);
        const alone = panes().filter((x) => x.tab === here && x.terminal).length < 2;
        pull(alone ? [] : [a.address], "tab", cx);
      })
      .child(this.portrait(a, ail));
    const size = this.side ? 10 : 12;
    const block = v_flex()
      .flex_1()
      .min_w(0)
      .gap(Math.round(size / 2))
      .overflow_hidden()
      .child(
        txt(clip(name, this.side ? 15 : 22), size + 2, fatal(this.models[a.address]) ? "#f8d858" : ail.poison ? POISON : WHITE)
          .id(`${a.address}-name`)
          .when(!!ail.poison, (el) => el.tooltip(ail.poison)),
      )
      .when(this.side, (el) => el.child(txt(clip(model, 16), 10, CYAN)))
      .child(this.stats(a, size, status, time));
    if (this.side) return row.child(block);
    return row.child(block).child(
      v_flex()
        .flex_none()
        .w(190)
        .gap(8)
        .child(txt(clip(model, 16), 10, CYAN))
        .child(txt(clip(a.space_name, 16), 10, DIM)),
    );
  }

  party(all) {
    const start = this.side
      ? 0
      : Math.min(Math.max(0, this.pi - PARTY_ROWS + 1), Math.max(0, all.length - PARTY_ROWS));
    const rows = (this.side ? all : all.slice(start, start + PARTY_ROWS)).map((a, i) => this.member(a, start + i));
    const body = all.length
      ? v_flex()
          .relative()
          .children(rows)
          .child(cursor("party-cursor", (this.pi - start) * (this.side ? SIDE_ROW : ROW) + ((this.side ? SIDE_ROW : ROW) - 20) / 2, this.col === "party" ? "on" : "off", this.side ? 2 : 10))
      : div().p(24).child(txt("No agents.", 12, DIM));
    const inner = v_flex().relative().size_full().p(14);
    if (this.side) return win(inner.id("party-scroll").overflow_y_scrollbar().child(body)).flex_shrink_1().min_h(0);
    return win(inner.overflow_hidden().child(body)).flex_1().min_w(0).h_full();
  }

  commands() {
    const rows = this.cmds.map(([label], i) =>
      h_flex()
        .id(`cmd-${i}`)
        .h(CMD_ROW)
        .pl(50)
        .items_center()
        .cursor_pointer()
        .on_hover((over, cx) => {
          if (!over || (this.col === "cmd" && this.ci === i)) return;
          this.col = "cmd";
          this.ci = i;
          sfx("move");
          cx.notify();
        })
        .on_click((_e, cx) => {
          this.col = "cmd";
          this.ci = i;
          this.confirm();
          cx.notify();
        })
        .child(txt(label, 14)),
    );
    return win(
      v_flex()
        .relative()
        .p(14)
        .child(
          v_flex()
            .relative()
            .children(rows)
            .child(
              cursor(
                "cmd-cursor",
                this.ci * CMD_ROW + (CMD_ROW - 20) / 2,
                this.col === "cmd" ? "on" : "held",
              ),
            ),
        ),
    );
  }

  stat(label, value) {
    return h_flex()
      .id(`stat-${label}`)
      .justify_between()
      .items_center()
      .tooltip(TIPS[label])
      .child(txt(label, 12, CYAN))
      .child(txt(value, 12));
  }

  summary(all) {
    const steps = all.reduce((n, a) => n + (this.models[a.address]?.turns ?? 0), 0);
    return win(
      v_flex()
        .relative()
        .px(18)
        .py(14)
        .gap(10)
        .child(this.stat("Time", clock(this.now)))
        .child(this.stat("Steps", steps))
        .child(this.stat("GP", this.gp == null ? "--" : Math.round(this.gp))),
    ).flex_none();
  }

  render() {
    const all = agents();
    if (this.side)
      return v_flex()
        .id("jrpg-side")
        .size_full()
        .gap(6)
        .child(this.party(all))
        .child(this.summary(all))
        .child(div().flex_1())
        .child(this.commands());
    return h_flex()
      .id("jrpg-menu")
      .size_full()
      .gap(6)
      .track_focus(this.handle)
      .on_key_down((e, cx) => this.key(e, cx))
      .opacity(this.shown ? 1 : 0)
      .transition("opacity", { duration: 160, easing: "ease-out" })
      .child(this.party(all))
      .child(
        v_flex()
          .flex_none()
          .w(260)
          .h_full()
          .gap(6)
          .child(this.commands())
          .child(this.summary(all))
          .child(div().flex_1()),
      );
  }
}

const REVIEW_STATE = {
  approved: ["Approved", "#80f080"],
  changes: ["Changes", "#f88870"],
  waiting: ["Waiting", DIM],
};

const MY_STATE = {
  approved: ["Approved", "#80f080"],
  changes: ["Changes", "#f88870"],
  commented: ["Commented", CYAN],
  unreviewed: ["Unreviewed", "#f8d870"],
};
const CI_STATE = {
  pass: ["CI ok", "#80f080"],
  fail: ["CI fail", "#f88870"],
  running: ["CI ...", "#f8d870"],
  none: ["", DIM],
};

class Reviews {
  init(p, cx) {
    this.mine = p.role === "mywork";
    this.key = `jrpg-menu.refresh.${p.role}`;
    this.seen = shared(this.key) ?? 0;
    this.data = null;
    this.error = null;
    this.load(cx);
    cx.timer.every(120000, (cx) => this.load(cx));
  }

  load(cx) {
    if (checking() || this.loading) return;
    this.loading = true;
    cx.notify();
    cx.spawn(async (cx) => {
      try {
        const r = await exec("python3", [`${appHome()}/${HOME}/reviews.py`, this.mine ? "mine" : "review"], { timeout: 40000 });
        const d = JSON.parse(r.stdout || "{}");
        this.error = d.error ?? null;
        if (!d.error) this.data = d;
      } catch (e) {
        this.error = String(e?.message ?? e);
      }
      this.loading = false;
      cx.notify();
    });
  }

  pr(p) {
    const [label, color] = REVIEW_STATE[p.state];
    return {
      id: `pr-${p.repo}-${p.number}`,
      url: p.url,
      title: p.title,
      desc: [
        h_flex()
          .gap(10)
          .child(txt(`#${p.number}`, 10, DIM))
          .child(txt(clip(p.author, 16), 10, CYAN)),
        h_flex()
          .gap(10)
          .child(txt(`${p.days}d`, 10, p.days >= 7 ? "#f8d870" : WHITE))
          .child(txt(`+${p.plus}`, 10, "#80f080"))
          .child(txt(`-${p.minus}`, 10, "#f88870"))
          .child(txt(p.draft ? "Draft" : label, 10, p.draft ? DIM : color)),
      ],
    };
  }

  myPr(p) {
    const [label, color] = p.draft ? ["Draft", DIM] : MY_STATE[p.state];
    const [ci, ciColor] = CI_STATE[p.ci];
    const who = p.by && !p.draft ? clip(p.by, 14) : p.state === "unreviewed" && !p.draft ? `for ${p.open}` : "";
    return {
      id: `mine-${p.repo}-${p.number}`,
      url: p.url,
      title: p.title,
      desc: [
        h_flex()
          .gap(10)
          .child(txt(`#${p.number}`, 10, DIM))
          .child(txt(`open ${p.open}`, 10, WHITE))
          .child(txt(ci, 10, ciColor)),
        h_flex()
          .gap(10)
          .child(txt(label, 10, color))
          .child(txt(who, 10, p.by ? CYAN : color))
          .child(txt(`+${p.plus}`, 10, "#80f080"))
          .child(txt(`-${p.minus}`, 10, "#f88870")),
      ],
    };
  }

  render(cx) {
    const asked = shared(this.key) ?? 0;
    if (asked > this.seen) {
      this.seen = asked;
      cx.timer.after(1, (cx) => this.load(cx));
    }
    const bumps = this.data?.bumps;
    const items = (this.data?.prs ?? []).map((p) => (this.mine ? this.myPr(p) : this.pr(p)));
    if (bumps?.count)
      items.push({
        id: "pr-bumps",
        url: bumps.url,
        title: `${bumps.count} dep bumps`,
        desc: [txt("Renovate", 10, CYAN), txt(`${bumps.approved} approved`, 10, DIM)],
      });
    this.hover = Math.min(this.hover ?? 0, Math.max(0, items.length - 1));
    const head = h_flex()
      .id("reviews-head")
      .justify_between()
      .items_center()
      .px(18)
      .py(12)
      .cursor_pointer()
      .on_click((_e, cx) => {
        sfx("confirm");
        this.load(cx);
      })
      .child(txt(this.mine ? "My Work" : "Reviews", 14))
      .child(txt(this.loading ? "..." : String(items.length), 12, CYAN));
    let desc;
    if (this.error) desc = [txt(clip(this.error, 30), 10, "#f88870")];
    else if (this.data && !items.length) desc = [txt(this.mine ? "No open PRs." : "Nothing to review.", 10, DIM)];
    else desc = items[this.hover]?.desc ?? [];
    const rows = items.map((item, i) =>
      h_flex()
        .id(item.id)
        .h(LIST_ROW)
        .pl(44)
        .items_center()
        .cursor_pointer()
        .on_hover((over, cx) => {
          if (!over || this.hover === i) return;
          this.hover = i;
          sfx("move");
          cx.notify();
        })
        .on_click((_e, cx) => {
          sfx("confirm");
          cx.open_url(item.url);
        })
        .child(txt(clip(item.title, 28), 10)),
    );
    const list = v_flex()
      .relative()
      .children(rows)
      .when(items.length > 0, (el) => el.child(cursor("reviews-cursor", this.hover * LIST_ROW + (LIST_ROW - 20) / 2, "on", 6)));
    return v_flex()
      .size_full()
      .gap(6)
      .child(win(head).flex_none())
      .child(win(v_flex().relative().h(58).px(18).py(12).gap(8).children(desc)).flex_none())
      .child(
        win(div().relative().size_full().p(10).child(div().id("reviews-scroll").size_full().overflow_y_scrollbar().child(list)))
          .flex_1()
          .min_h(0),
      );
  }
}

export default class JrpgMenu extends View {
  init(p, cx) {
    const pr = props() ?? p ?? {};
    this.role = pr.role === "bar" ? new Bar() : pr.role === "reviews" || pr.role === "mywork" ? new Reviews() : new Menu();
    this.role.init(pr, cx);
  }

  close() {
    this.role.close?.();
  }

  render(cx) {
    return this.role.render(cx);
  }
}
