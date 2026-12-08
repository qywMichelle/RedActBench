"""Messages transport; the environment sees only the model's action text."""
import os


def request_body(args, content):
    if args.provider == 'anthropic' and isinstance(content, list):
        blocks = []
        for block in content:
            if block['type'] == 'text':
                blocks.append(block)
            else:
                url = block['image_url']['url']
                blocks.append({'type': 'image', 'source': {'type': 'base64',
                               'media_type': 'image/png', 'data': url.split(',', 1)[1]}})
        content = blocks
    body = {'model': args.deployment, 'messages': [{'role': 'user', 'content': content}],
            'max_tokens': args.max_output_tokens}
    if args.provider == 'openai':
        body.update(temperature=1.0, top_p=0.95, seed=0)
    return body


def send(session, args, body):
    key = os.environ['REDACT_API_KEY']
    if args.provider == 'anthropic':
        headers = {'x-api-key': key, 'anthropic-version': '2023-06-01'}
    elif args.auth == 'api-key':
        headers = {'api-key': key}
    else:
        headers = {'Authorization': 'Bearer ' + key}
    response = session.post(args.url, json=body, headers=headers, timeout=(10, args.timeout),
                            allow_redirects=False)
    response.raise_for_status()
    result = response.json()
    if args.provider == 'anthropic':
        text = ''.join(block['text'] for block in result['content'] if block['type'] == 'text')
        return text, result.get('usage'), result.get('stop_reason')
    choice = result['choices'][0]
    return choice['message'].get('content') or '', result.get('usage'), choice.get('finish_reason')
