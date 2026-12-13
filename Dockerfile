FROM python:3.12-slim

WORKDIR /app

# No dependencies to install: the harness is standard library only.
COPY . .

# Fail the build if the suite does not pass.
RUN python -m unittest discover -s tests -q \
    && python -m rag_eval probes \
    && python -m rag_eval gold-check

ENTRYPOINT ["python", "-m", "rag_eval"]
CMD ["run"]
