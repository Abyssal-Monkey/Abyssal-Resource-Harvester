# SAM.gov research and data notice collector

## Purpose

Collect recent federal notices whose titles match research/data-related search terms. This is a discovery signal, not an assertion that a notice is a suitable contract.

## Enablement

The official SAM.gov Get Opportunities API requires a public API key. The collector reads it only from the \`SAM_API_KEY\` environment variable. Never put the key in source files, the inbox, output JSON, or chat.

To enable it, generate a public API key from the SAM.gov account details page and add it to the repository as an Actions secret named \`SAM_API_KEY\`. The workflow runs in skip mode when the secret is absent.

## What it collects

The collector searches a rolling 30-day posting window for: market research, data analysis, research, survey, evaluation, and information management. It retains active solicitations, combined synopsis/solicitations, sources-sought notices, presolicitations, and special notices; removes expired notices and duplicates by notice ID.

It records notice ID, title, agency, posting date, response deadline, NAICS code, set-aside, place of performance, and the official notice URL. Contract value is not inferred from absent data.

## Critical limitations

- SAM.gov metadata does not establish that work is remote.
- Federal solicitations may require an eligible registered entity, specific NAICS/qualifications, insurance, clearances, or formal bid capacity.
- A sources-sought notice is market research, not necessarily an open paid contract.
- Read the full statement of work, amendments, eligibility rules, and submission instructions before considering any response.
- No vendor registration, account creation, bid, application, or contact with an agency is performed.

## Source

GSA's official API documentation: https://open.gsa.gov/api/get-opportunities-public-api/ . It specifies the v2 search endpoint, mandatory API key, date-window parameters, pagination, and response fields.
