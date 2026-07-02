import { NextResponse } from "next/server";

const conversations = [
  {
    phone: "+573001234567",
    name: "Camila Rios",
    lastMsg: "Si, en un rato envio el recibo.",
    unread: 2,
  },
  {
    phone: "+573009876543",
    name: "Andres Mejia",
    lastMsg: "Me interesa retomar el credito educativo.",
    unread: 1,
  },
];

const messages = [
  {
    id: 1,
    text: "Hola, te escribe CoopFuturo. Te enviamos la informacion por aqui?",
    direction: "OUTBOUND",
    createdAt: new Date(Date.now() - 22 * 60_000).toISOString(),
  },
  {
    id: 2,
    text: "Hola, si estoy interesada. Puedo enviar el recibo en la tarde.",
    direction: "INBOUND",
    createdAt: new Date(Date.now() - 17 * 60_000).toISOString(),
  },
];

export async function GET(request: Request) {
  const { searchParams } = new URL(request.url);
  const phone = searchParams.get("phone");

  if (phone) {
    const conversation = conversations.find((item) => item.phone === phone) ?? conversations[0];
    return NextResponse.json({ messages, name: conversation?.name ?? "Contacto" });
  }

  return NextResponse.json({ conversations });
}

export async function POST(request: Request) {
  const body = await request.json().catch(() => ({}));
  return NextResponse.json({
    message: {
      id: Date.now(),
      text: String(body.text ?? ""),
      direction: "OUTBOUND",
      createdAt: new Date().toISOString(),
    },
  });
}
