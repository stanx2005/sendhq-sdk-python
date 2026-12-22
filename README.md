# SendHQ.app Python SDK

The SendHQ.app REST API client for Python 3.10 and newer. It uses the Python standard library and reads `SENDHQ_API_KEY` by default. This checkout contains version `0.2.0`.

Install from the root of this checkout with `python -m pip install .` in a virtual environment. Set `SENDHQ_API_KEY` to a server-side key with the `send` scope. Replace the sample sender with an address on your verified domain and use a recipient you control.

```python
from sendhq import SendHQ, SendHQError

client = SendHQ()
try:
    result = client.send_email(
        {
            "from": "sender@verified.example",
            "to": "recipient@example.net",
            "subject": "Your receipt",
            "text": "Thanks for your order.",
        },
        idempotency_key="receipt-order-123",
    )
    print(result.data)
except SendHQError as error:
    print(error.status, error.code)
```

Methods come from the public OpenAPI document. Authenticated methods require a key with the scope specified in the API reference. Reuse the same idempotency key for retries of the same send. The client makes one HTTP attempt per call. `TransportError` identifies a network failure or invalid successful response.

The generated REST methods track the [public OpenAPI contract](https://app.sendhq.app/openapi.json). To run the package tests from this checkout, run `PYTHONPATH=src python -m unittest discover -s tests`.

## Pricing

[Pricing](https://sendhq.app/pricing/) · Trial $0 for 7 days, 2,000 emails/day, no card. Pro $7/month for 25,000 emails. Scale $20/month for 100,000. Metered overage $0.50 per started 1,000. Volume by quote.

## SendHQ repositories

[Website](https://sendhq.app/) · [API docs](https://sendhq.app/docs/) · [SendHQ product](https://github.com/stanx2005/sendhq) · [MCP connection examples](https://github.com/stanx2005/sendhq-mcp) · [Node.js SDK](https://github.com/stanx2005/sendhq-sdk-node) · [CLI](https://github.com/stanx2005/sendhq-cli) · [PHP SDK](https://github.com/stanx2005/sendhq-sdk-php)

## License

[MIT](LICENSE).
