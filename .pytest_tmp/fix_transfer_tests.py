from pathlib import Path
p=Path('frontend/src/app/wealth-intelligence/planningFireTransfer.ts');s=p.read_text().replace('!Number.isInteger(assumptions.horizon_months)', 'assumptions.horizon_months === null || !Number.isInteger(assumptions.horizon_months)');s=s.replace('|| /^-(?:[1-9]|0*1(?:\\.0*)?$)/.test(assumptions.expected_return_rate)', '|| (assumptions.expected_return_rate.startsWith("-") && !/^-0(?:\\.\\d+)?$/.test(assumptions.expected_return_rate))\n      || (assumptions.inflation_rate !== null && assumptions.inflation_rate.startsWith("-") && !/^-0(?:\\.\\d+)?$/.test(assumptions.inflation_rate))');p.write_text(s)
p=Path('frontend/src/app/wealth-intelligence/fire/page.test.tsx');s=p.read_text().replace('const analyzeFireMock', '''vi.mock("@/contexts/AuthContext", () => ({ useAuth: () => ({ user: { id: "synthetic" }, token: "test", isLoading: false }) }));
vi.mock("../TransientAnalysisContext", () => ({ useTransientAnalysis: () => ({ fireProposal: null, clearFireProposal: vi.fn() }) }));
const analyzeFireMock''');p.write_text(s)
p=Path('frontend/src/app/wealth-intelligence/planning/components/ProjectionCapability.test.tsx');s=p.read_text().replace('const api =', '''vi.mock("next/navigation", () => ({ useRouter: () => ({ push: vi.fn() }) }));
vi.mock("../../TransientAnalysisContext", () => ({ useTransientAnalysis: () => ({ proposeFire: vi.fn() }) }));
const api =''');p.write_text(s)
