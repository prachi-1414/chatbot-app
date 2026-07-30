import json
import os
import boto3
import anthropic
from datetime import datetime

# Initialize clients
dynamodb = boto3.resource('dynamodb', region_name='us-east-1')
table = dynamodb.Table('ConversationHistory')
anthropic_client = anthropic.Anthropic(api_key=os.environ['ANTHROPIC_API_KEY'])

def lambda_handler(event, context):
    # Handle CORS preflight
    if event.get('httpMethod') == 'OPTIONS':
        return cors_response(200, {})

    try:
        body = json.loads(event['body'])
        user_message = body['message']
        session_id = body.get('session_id', 'default')

        # Load conversation history from DynamoDB
        history = get_history(session_id)

        # Add new user message
        history.append({"role": "user", "content": user_message})

        # Call Claude API
        response = anthropic_client.messages.create(
            model="claude-sonnet-4-20250514",
            max_tokens=1024,
            system="You are a helpful assistant. Be concise and friendly.",
            messages=history
        )

        assistant_reply = response.content[0].text

        # Add assistant reply to history
        history.append({"role": "assistant", "content": assistant_reply})

        # Save updated history to DynamoDB
        save_history(session_id, history)

        return cors_response(200, {
            "reply": assistant_reply,
            "session_id": session_id
        })

    except Exception as e:
        return cors_response(500, {"error": str(e)})


def get_history(session_id):
    try:
        result = table.get_item(Key={'session_id': session_id})
        return result.get('Item', {}).get('history', [])
    except:
        return []


def save_history(session_id, history):
    # Keep last 20 messages to avoid token overflow
    history = history[-20:]
    table.put_item(Item={
        'session_id': session_id,
        'history': history,
        'updated_at': datetime.utcnow().isoformat()
    })


def cors_response(status_code, body):
    return {
        'statusCode': status_code,
        'headers': {
            'Content-Type': 'application/json',
            'Access-Control-Allow-Origin': '*',
            'Access-Control-Allow-Headers': 'Content-Type',
            'Access-Control-Allow-Methods': 'POST,OPTIONS'
        },
        'body': json.dumps(body)
    }