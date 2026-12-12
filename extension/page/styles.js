// Shadow root styles: system font, light and dark
export const css = `
.ui {
  color-scheme: light dark; font: 13px/1.35 system-ui, sans-serif; color: var(--ink);
  --ink: light-dark(#1b1f24, #e6e9ec); --bg: light-dark(#fff, #1f2328);
  --sunk: light-dark(#f1f3f5, #16191d); --rule: light-dark(#cfd5dc, #3a4149);
  --muted: light-dark(#5d6670, #9aa3ad); --accent: light-dark(#1f6fe0, #5b9cff);
  --high: #d93025; --normal: #e39b00; --low: #8a939c;
}
.ui * {box-sizing: border-box; font: inherit; color: inherit; margin: 0}
.overlay {position: fixed; inset: 0; pointer-events: none}
.box {position: fixed; border-radius: 2px; outline: 2px solid var(--accent); outline-offset: 1px;
  background: color-mix(in srgb, var(--accent) 12%, transparent)}
.box.region {outline-style: dashed; background: color-mix(in srgb, var(--accent) 22%, transparent)}
.box.outline {background: none}
.box.flash {outline-width: 3px; animation: flash 1.5s ease-out forwards}
@keyframes flash {0%, 40% {opacity: 1} 100% {opacity: 0}}
.tag {position: fixed; padding: 2px 6px; border-radius: 3px; white-space: nowrap; font-size: 12px;
  background: var(--accent); color: #fff; max-width: 60vw; overflow: hidden; text-overflow: ellipsis}
.pin {position: fixed; width: 12px; height: 12px; padding: 0; border-radius: 50%; cursor: pointer;
  pointer-events: auto; border: 2px solid var(--c); background: var(--c);
  box-shadow: 0 0 0 1.5px #fff, 0 1px 3px #0006}
.pin[data-n]::after {content: attr(data-n); position: absolute; left: 7px; bottom: 7px; min-width: 14px;
  padding: 0 3px; border-radius: 7px; font: 600 10px/14px system-ui, sans-serif; text-align: center;
  background: var(--ink); color: var(--bg)}
.pin.review, .dot.review {background: var(--bg)}
.high {--c: var(--high)} .normal {--c: var(--normal)} .low {--c: var(--low)}
.layer {position: fixed; inset: 0; cursor: crosshair}
.hint {position: fixed; top: 8px; left: 50%; translate: -50% 0; padding: 4px 10px; border-radius: 4px;
  background: var(--bg); border: 1px solid var(--rule); color: var(--muted); pointer-events: none}
button, select, textarea, input {background: var(--bg); border: 1px solid var(--rule); border-radius: 4px}
button {padding: 3px 8px; cursor: pointer; display: inline-flex; align-items: center; gap: 4px}
button:hover {border-color: var(--accent)}
button.icon {border-color: transparent; padding: 2px; color: var(--muted)}
button.primary {background: var(--accent); border-color: var(--accent); color: #fff}
select {padding: 2px 4px; max-width: 9em}
select.project {max-width: none}
option {background: var(--bg); color: var(--ink)}
.row {display: flex; gap: 6px; align-items: center; flex-wrap: wrap}
.grow {flex: 1}
.panel, .dialog {position: fixed; background: var(--bg); border: 1px solid var(--rule); border-radius: 8px;
  box-shadow: 0 4px 16px #0003}
.panel {display: flex; flex-direction: column; gap: 6px; padding: 6px; max-width: min(440px, 90vw)}
.panel.br {right: 12px; bottom: 12px} .panel.bl {left: 12px; bottom: 12px}
.panel.tr {right: 12px; top: 12px; flex-direction: column-reverse}
.panel.tl {left: 12px; top: 12px; flex-direction: column-reverse}
.bar {display: flex; gap: 4px; justify-content: flex-end; align-items: center}
.bar button {border-color: transparent; padding: 3px 6px}
.bar button.on {color: var(--accent)}
.bar button:not(.on):not(.count) {color: var(--muted)}
.count {min-width: 28px; justify-content: center; font-weight: 600}
.error {color: var(--high); max-width: 240px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap}
.body {display: flex; flex-direction: column; gap: 6px}
.list {max-height: 50vh; overflow: auto; display: flex; flex-direction: column; gap: 2px}
.item {display: flex; align-items: center}
.item.away .text {opacity: .7}
.note {display: grid; grid-template-columns: 12px 1fr; gap: 0 6px; text-align: left; border-color: transparent;
  flex: 1; min-width: 0}
.note:hover {background: var(--sunk)}
.note .text {overflow: hidden; text-overflow: ellipsis; white-space: nowrap}
.note .meta {grid-column: 2; color: var(--muted); font-size: 12px}
.dot {width: 10px; height: 10px; border-radius: 50%; margin-top: 3px; border: 2px solid var(--c); background: var(--c)}
.empty {color: var(--muted); padding: 8px}
.path {color: var(--muted); font-size: 12px; font-weight: 600; padding: 6px 8px 2px; overflow-wrap: anywhere}
.settings {border-top: 1px solid var(--rule); padding-top: 6px; color: var(--muted)}
.dialog {width: 340px; padding: 10px; display: flex; flex-direction: column; gap: 8px; pointer-events: auto}
.crumb {color: var(--muted); font-size: 12px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap}
textarea, .title {width: 100%; padding: 6px}
textarea {resize: vertical}
.thread {display: flex; flex-direction: column; gap: 4px; max-height: 30vh; overflow: auto}
.event {background: var(--sunk); border-radius: 4px; padding: 4px 6px; white-space: pre-wrap}
.event small {color: var(--muted)}
.ui.shot :is(.panel, .dialog, .pin, .tag, .hint, .flash) {display: none}
`
