// Small helpers, and what the page knows at this moment. Every other file uses this one.
import {t} from './i18n.js';

export const $ = id => document.getElementById(id),
  wait = ms => new Promise(r => setTimeout(r, ms)),
  cap = s => (s ? s[0].toUpperCase() + s.slice(1) : ''),
  clock = s => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, '0')}`,
  wide = () => innerWidth >= 1240 && innerHeight >= 620;

export const now = {
  pose: null, // the newest pose of the simulation, about 30 times a second
  info: null, // the scene: its shapes, objects and places
  state: null, // everything slower: goals, conversation, suggestions
  lang: '',
  sending: false, // a command is being worked out
  switching: false, // another scene is being opened
  selected: null, // the object you clicked
  shown: undefined, // the answer that is on the screen
};
export const live = () => now.pose && now.pose.live !== 'off',
  ready = () =>
    now.pose &&
    !now.pose.stopped &&
    !now.pose.busy &&
    !now.pose.thinking &&
    !now.sending &&
    !live() &&
    !now.switching,
  carried = () => now.pose?.holding || now.selected;

export const store = {
  get: k => {
    try {
      return localStorage.getItem(k);
    } catch {
      return null;
    }
  },
  set: (k, v) => {
    try {
      localStorage.setItem(k, v);
    } catch {
      /* private window */
    }
  },
};
export const make = (tag, text, cls) => {
  const e = document.createElement(tag);
  if (text !== undefined) e.textContent = text;
  if (cls) e.className = cls;
  return e;
};
export const ICON = {
  y: '<svg viewBox="0 0 24 24"><path d="M4 12.500l5.500 5.500L20 6.500"/></svg>',
  n: '<svg viewBox="0 0 24 24"><path d="M6 6l12 12M18 6L6 18"/></svg>',
  s: '<svg viewBox="0 0 24 24"><path d="M6 12h12"/></svg>',
};

// The line above the controls: what the robot answers.
export function say(kind, head, text, said = '') {
  $('said').textContent = said;
  $('kind').className = kind;
  $('kind').textContent = t(head);
  $('reason').textContent = kind === 'execute' || kind === 'answer' ? text : t(text);
}
