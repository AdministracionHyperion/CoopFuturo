import { NextResponse } from "next/server";

const totals = {
  A: {
    stages: [
      { key: "nuevo", label: "Nuevo", count: 11000 },
      { key: "llamado", label: "Llamado", count: 4180 },
      { key: "interesado", label: "Interesado", count: 2640 },
      { key: "whatsapp_enviado", label: "WhatsApp enviado", count: 2310 },
      { key: "respondio", label: "Respondio", count: 1450 },
      { key: "caliente", label: "Caliente", count: 890 },
      { key: "en_gestion", label: "En gestion", count: 540 },
    ],
    won: 210,
    lost: 96,
  },
  B: {
    stages: [
      { key: "nuevo", label: "Nuevo", count: 20000 },
      { key: "llamado", label: "Llamado", count: 120 },
      { key: "interesado", label: "Interesado", count: 80 },
      { key: "whatsapp_enviado", label: "WhatsApp enviado", count: 4500 },
      { key: "respondio", label: "Respondio", count: 2100 },
      { key: "caliente", label: "Caliente", count: 1490 },
      { key: "en_gestion", label: "En gestion", count: 840 },
    ],
    won: 720,
    lost: 240,
  },
};

export async function GET(request: Request) {
  const { searchParams } = new URL(request.url);
  const flowParam = searchParams.get("flow");
  const selected =
    flowParam === "A" || flowParam === "B"
      ? totals[flowParam]
      : {
          stages: totals.A.stages.map((stage, index) => {
            const matching = totals.B.stages[index];
            return {
              ...stage,
              count: stage.count + (matching?.count ?? 0),
            };
          }),
          won: totals.A.won + totals.B.won,
          lost: totals.A.lost + totals.B.lost,
        };

  const totalLeads = selected.stages[0]?.count ?? 0;
  const hotLeads = selected.stages.find((stage) => stage.key === "caliente")?.count ?? 0;
  const responded = selected.stages.find((stage) => stage.key === "respondio")?.count ?? 0;
  const contactRate = totalLeads > 0 ? (responded / totalLeads) * 100 : 0;
  const closeRate = selected.won + selected.lost > 0 ? (selected.won / (selected.won + selected.lost)) * 100 : 0;

  return NextResponse.json({
    stages: selected.stages,
    won: selected.won,
    lost: selected.lost,
    totalLeads,
    hotLeads,
    contactRate,
    closeRate,
  });
}
