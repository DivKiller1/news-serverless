import json
import boto3
import os
from botocore.exceptions import BotoCoreError, ClientError

S3_BUCKET = os.environ.get('S3_BUCKET_NAME')
DYNAMODB_TABLE = os.environ.get('DYNAMODB_TABLE_NAME')
SNS_TOPIC_ARN = os.environ.get('SNS_TOPIC_ARN')
AWS_REGION = os.getenv('AWS_REGION', 'ap-south-1')

polly = boto3.client('polly', region_name=AWS_REGION)
s3 = boto3.client('s3', region_name=AWS_REGION)
dynamodb = boto3.resource('dynamodb', region_name=AWS_REGION)
sns = boto3.client('sns', region_name=AWS_REGION)
table = dynamodb.Table(DYNAMODB_TABLE)

def lambda_handler(event, context):
    for record in event['Records']:
        try:
            payload = json.loads(record['body'])
            text = payload['text']
            filename = payload['filename']

            # Synthesize speech with Polly
            polly_response = polly.synthesize_speech(
                Text=text,
                OutputFormat='mp3',
                VoiceId='Joanna'
            )
            audio_stream = polly_response.get('AudioStream')
            if not audio_stream:
                print("No AudioStream in the response")
                continue
            audio_bytes = audio_stream.read()

            # Upload audio bytes to S3 under 'audio/' prefix
            s3.put_object(
                Bucket=S3_BUCKET,
                Key=f'audio/{filename}',
                Body=audio_bytes,
                ContentType='audio/mpeg',
                ACL='public-read'
            )
            audio_url = f"https://{S3_BUCKET}.s3.{AWS_REGION}.amazonaws.com/audio/{filename}"

            # Save metadata in DynamoDB
            table.put_item(Item={
                'filename': filename,
                'summary': text,
                's3_url': audio_url
            })

            # Publish notification
            if SNS_TOPIC_ARN:
                sns.publish(
                    TopicArn=SNS_TOPIC_ARN,
                    Message=json.dumps({'default': f'Audio file {filename} is ready at {audio_url}'}),
                    MessageStructure='json'
                )
            print(f"Processed audio for {filename}")

        except Exception as e:
            print(f"Error processing record: {e}")

    return {"statusCode": 200}
