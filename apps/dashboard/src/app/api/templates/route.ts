import { NextResponse } from "next/server";

const templates = [
  {
    id: 1,
    name: "continuacion_preaprobado",
    content: "Hola {{1}}, tienes un cupo preaprobado CoopFuturo. Envia tu recibo para continuar.",
    language: "es_CO",
    status: "APPROVED",
  },
  {
    id: 2,
    name: "reactivacion_empatica",
    content: "Hola {{1}}, queremos ayudarte a retomar tu credito educativo cuando estes listo.",
    language: "es_CO",
    status: "APPROVED",
  },
];

export async function GET() {
  return NextResponse.json({ templates });
}

export async function POST(request: Request) {
  const body = await request.json().catch(() => ({}));
  return NextResponse.json(
    {
      template: {
        id: Date.now(),
        name: String(body.name ?? "plantilla_demo"),
        content: String(body.content ?? ""),
        language: String(body.language ?? "es"),
        status: "PENDING",
      },
    },
    { status: 201 }
  );
}
