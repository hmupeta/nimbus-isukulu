import { PageHeader } from "../components/ui";

const ITEMS = {
  payroll: ["Payroll", "Monthly payslips with PAYE, NAPSA and NHIMA. The design and statutory logic are ready; the screens come in the next build."],
};

export default function ComingSoon({ item }) {
  const [title, text] = ITEMS[item] || ["Coming soon", "This part of the system is planned for a later build."];
  return (
    <div className="page">
      <PageHeader title={title} />
      <div className="card"><p>{text}</p></div>
    </div>
  );
}
