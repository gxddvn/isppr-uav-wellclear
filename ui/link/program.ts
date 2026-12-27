// Зв'язок із програмою через канал Qt. Саму бібліотеку каналу вставляє вікно, omyn/desktop/page.py.

import type { ProgramMessage } from "./contract";
import { Conversation, type Link, type Listener } from "./link";

interface Program {
  send(text: string): void;
  message: { connect(receive: (text: string) => void): void };
}

declare global {
  interface Window {
    qt?: { webChannelTransport: object };
    QWebChannel?: new (transport: object, ready: (channel: { objects: { program: Program } }) => void) => object;
  }
}

export function connectToProgram(listener: Listener): Promise<Link> {
  const { qt, QWebChannel } = window;
  if (!qt || !QWebChannel) return Promise.reject(new Error("Сторінку відкрито не у вікні програми"));
  return new Promise((resolve) => {
    new QWebChannel(qt.webChannelTransport, ({ objects: { program } }) => {
      const conversation = new Conversation((message) => program.send(JSON.stringify(message)), listener);
      program.message.connect((text) => conversation.receive(JSON.parse(text) as ProgramMessage));
      resolve(conversation);
    });
  });
}
