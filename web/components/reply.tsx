import Markdown from "react-markdown";

// Model output is untrusted: a rendered image or link could carry data to an attacker.
export function Reply({ text }: { text: string }) {
  return (
    <div className="markdown">
      <Markdown disallowedElements={["img", "a"]} unwrapDisallowed>
        {text}
      </Markdown>
    </div>
  );
}
