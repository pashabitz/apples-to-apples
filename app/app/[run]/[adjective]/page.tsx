import { redirect } from "next/navigation";

export default async function AdjectivePage({ params }: PageProps<"/[run]/[adjective]">) {
  const { run, adjective } = await params;
  redirect(`/${encodeURIComponent(run)}?adjective=${encodeURIComponent(adjective)}`);
}
