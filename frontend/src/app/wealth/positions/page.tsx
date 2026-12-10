import { redirect } from "next/navigation";

// The historical positions endpoint is not mounted. Keep deep links useful
// through the current allocation surface, which includes the position list.
export default function PositionsPage() {
  redirect("/wealth/allocation");
}
