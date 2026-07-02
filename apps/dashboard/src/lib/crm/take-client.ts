"use server";

import { revalidatePath } from "next/cache";
import { findDemoLead } from "@/lib/crm/demo-leads";

export async function takeClient(leadId: number): Promise<{ ok: boolean; error?: string }> {
  const lead = findDemoLead(leadId);

  if (!lead) {
    return { ok: false, error: "No encontramos este cliente." };
  }

  revalidatePath("/crm");
  revalidatePath("/crm/clientes");
  revalidatePath("/crm/conversaciones");

  return { ok: true };
}
