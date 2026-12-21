export function PageHeading({
  eyebrow,
  title,
  description,
  action,
}: {
  eyebrow: string;
  title: string;
  description: string;
  action?: React.ReactNode;
}) {
  return (
    <div className="flex flex-col md:flex-row md:items-end justify-between gap-4 mb-8">
      <div>
        <p className="text-xs font-bold tracking-[.18em] text-[#176b4d] uppercase">{eyebrow}</p>
        <h1 className="text-3xl md:text-4xl font-semibold tracking-tight mt-2">{title}</h1>
        <p className="text-[#68736c] mt-2 max-w-2xl">{description}</p>
      </div>
      {action}
    </div>
  );
}
