"use client";

import Stack from "@mui/material/Stack";
import Table from "@mui/material/Table";
import TableBody from "@mui/material/TableBody";
import TableCell from "@mui/material/TableCell";
import TableContainer from "@mui/material/TableContainer";
import TableHead from "@mui/material/TableHead";
import TableRow from "@mui/material/TableRow";
import Typography from "@mui/material/Typography";
import { useQuery } from "@tanstack/react-query";
import type { ReactNode } from "react";
import { AsyncContent, Badge, Card } from "@/components/ui";
import { useAuth } from "@/hooks/useAuth";
import { getMyRecords } from "@/lib/api";
import { queryKeys } from "@/lib/queryKeys";
import type { RecordsSummary } from "@/types/api";

const NOTE =
  "This shows what is on file. It is not a diagnosis, and it does not explain results. Your doctor can go through them with you.";

function Block({
  title,
  empty,
  rows,
  children,
}: {
  title: string;
  empty: string;
  rows: number;
  children: ReactNode;
}) {
  return (
    <Card sx={{ p: 0 }}>
      <Typography variant="h6" component="h2" sx={{ px: 2, pt: 2 }}>
        {title}
      </Typography>
      {rows === 0 ? (
        <Typography color="text.secondary" sx={{ p: 2 }}>
          {empty}
        </Typography>
      ) : (
        <TableContainer>
          <Table size="small" aria-label={title}>
            {children}
          </Table>
        </TableContainer>
      )}
    </Card>
  );
}

/** The four record tables. Used for the patient's own page and for a doctor viewing a patient they have an appointment with. */
export function RecordsTables({ r }: { r: RecordsSummary }) {
  return (
    <>
      <Block
        title="Lab results"
        empty="No lab results on file."
        rows={r.labs.length}
      >
        <TableHead>
          <TableRow>
            <TableCell>Date</TableCell>
            <TableCell>Test</TableCell>
            <TableCell>Result</TableCell>
            <TableCell>Reference</TableCell>
            <TableCell>Flag</TableCell>
          </TableRow>
        </TableHead>
        <TableBody>
          {r.labs.map((l) => (
            <TableRow key={l.id} hover>
              <TableCell>{l.date}</TableCell>
              <TableCell>{l.test}</TableCell>
              <TableCell>
                {l.value} {l.unit}
              </TableCell>
              <TableCell>{l.reference_range}</TableCell>
              <TableCell>
                <Badge tone={l.flag === "normal" ? "ok" : "neutral"}>
                  {l.flag}
                </Badge>
              </TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Block>
      <Block
        title="Medicines"
        empty="No medicines on file."
        rows={r.medications.length}
      >
        <TableHead>
          <TableRow>
            <TableCell>Medicine</TableCell>
            <TableCell>Dose</TableCell>
            <TableCell>Schedule</TableCell>
            <TableCell>Prescribed by</TableCell>
            <TableCell>Status</TableCell>
          </TableRow>
        </TableHead>
        <TableBody>
          {r.medications.map((m) => (
            <TableRow key={m.id} hover>
              <TableCell>{m.name}</TableCell>
              <TableCell>{m.dose}</TableCell>
              <TableCell>{m.schedule}</TableCell>
              <TableCell>{m.prescribed_by}</TableCell>
              <TableCell>
                <Badge tone={m.active ? "ok" : "neutral"}>
                  {m.active ? "Current" : "Stopped"}
                </Badge>
              </TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Block>
      <Block
        title="Allergies"
        empty="No allergies on file."
        rows={r.allergies.length}
      >
        <TableHead>
          <TableRow>
            <TableCell>Allergen</TableCell>
            <TableCell>Reaction</TableCell>
            <TableCell>Severity</TableCell>
          </TableRow>
        </TableHead>
        <TableBody>
          {r.allergies.map((a) => (
            <TableRow key={a.id} hover>
              <TableCell>{a.substance}</TableCell>
              <TableCell>{a.reaction}</TableCell>
              <TableCell>{a.severity}</TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Block>
      <Block
        title="Past visits"
        empty="No past visits on file."
        rows={r.visits.length}
      >
        <TableHead>
          <TableRow>
            <TableCell>Date</TableCell>
            <TableCell>Doctor</TableCell>
            <TableCell>Speciality</TableCell>
            <TableCell>Summary</TableCell>
          </TableRow>
        </TableHead>
        <TableBody>
          {r.visits.map((v) => (
            <TableRow key={v.id} hover>
              <TableCell>{v.date}</TableCell>
              <TableCell>{v.doctor}</TableCell>
              <TableCell>{v.specialty}</TableCell>
              <TableCell>{v.summary}</TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Block>
    </>
  );
}

/** The signed-in patient's own records (read-only). The server returns only this patient's rows. */
export function RecordsView() {
  const { user } = useAuth();
  const query = useQuery({
    queryKey: queryKeys.records(user?.id),
    queryFn: ({ signal }) => getMyRecords(signal),
    enabled: !!user,
    staleTime: 0,
  });

  return (
    <Stack spacing={2.5}>
      <Typography color="text.secondary">{NOTE}</Typography>
      <AsyncContent state={query}>
        {(r) => <RecordsTables r={r} />}
      </AsyncContent>
    </Stack>
  );
}
