# Runs execute the full planning pipeline against real GitHub and the open web

A Run of a Medium, Hard, or Expert Task executes the Harness's whole workflow (grill, spec, blueprint, build) with an Oracle playing the user, against a throwaway repository in a dedicated GitHub org, with open web access including SOFA. We chose this over a sandboxed, network-denied, build-only Run because the point of the bench is to see how planning quality and external research drive build time and correctness in conditions that match real use; isolating those away would hide exactly the bugs we want to catch.

## Consequences

- Runs are less repeatable: web content, GitHub latency, and Oracle phrasing vary between Runs. Every Run records its egress log and host load so that outliers can be explained rather than averaged away.
- Open web access makes adapted public Tasks searchable. Every egress request passes through a logging proxy that blocks known upstream solutions and flags Contamination, and adapted Tasks are mutated.
- Natural rate limits and outages are tagged as infrastructure faults but the Run continues, so Recovery is measured instead of discarded.
- Each Run creates GitHub repositories, issues, and labels that need cleanup, and uses a token scoped to the test org only.
