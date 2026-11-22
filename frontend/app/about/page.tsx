export default function About() {
  return (
    <div className="flex-1 overflow-y-auto">
      <div className="mx-auto max-w-2xl space-y-4 px-4 py-8 text-[15px] leading-relaxed">
        <h1 className="text-2xl font-semibold tracking-tight">About Campus Crackers</h1>
        <p>Campus Crackers is an AI helpdesk for Bennett University students, built as a Prompt Engineering / Generative AI / RAG course project.</p>
        <h2 className="pt-2 text-lg font-semibold">How it works</h2>
        <ol className="list-decimal space-y-1 pl-5">
          <li>Official university pages and documents are fetched, cleaned and split into chunks.</li>
          <li>When you ask a question, the most relevant chunks are retrieved first.</li>
          <li>Only if relevant text is found does the language model write an answer, citing the sources it used.</li>
          <li>If nothing relevant is found, or the answer can&apos;t be checked against the sources, Campus Crackers says so instead of guessing.</li>
        </ol>
        <p className="rounded-xl bg-warn-soft px-4 py-3 text-sm text-warn">Campus Crackers is a student project, not an official Bennett University service. Always confirm important decisions with the relevant university office.</p>
      </div>
    </div>
  );
}
