from aws_cdk import (
    Stack,
    Duration,
    CfnOutput,
    RemovalPolicy,
    aws_lambda as _lambda,
    aws_s3 as s3,
    aws_s3_deployment as s3deploy,
    aws_apigateway as apigw,
    aws_dynamodb as dynamodb,
    aws_sqs as sqs,
    aws_sns as sns,
    aws_sns_subscriptions as subs,
    aws_lambda_python_alpha as lambda_python,
    aws_lambda_event_sources as lambda_events,
    aws_ec2 as ec2,
    aws_iam as iam,
)
from constructs import Construct
import os


class NewsServerlessStack(Stack):
    def __init__(self, scope: Construct, construct_id: str, **kwargs):
        super().__init__(scope, construct_id, **kwargs)

        # S3 Bucket for audio storage
        audio_bucket = s3.Bucket(self, "NewsAudioBucket",
                                 removal_policy=RemovalPolicy.DESTROY,
                                 auto_delete_objects=True)

        # DynamoDB table for metadata
        news_table = dynamodb.Table(
            self, "NewsMetadataTable",
            partition_key=dynamodb.Attribute(name="filename", type=dynamodb.AttributeType.STRING),
            removal_policy=RemovalPolicy.DESTROY
        )

        # SQS queue for audio processing
        audio_queue = sqs.Queue(self, "AudioProcessingQueue",
                                visibility_timeout=Duration.seconds(60))

        # SNS topic for notifications
        notification_topic = sns.Topic(self, "NewsNotificationTopic")

        # Subscribe your email for notifications (replace with real email)
        notification_topic.add_subscription(
            subs.EmailSubscription("update_me@yourdomain.com")
        )

        # Lambda function for API backend
        api_lambda = lambda_python.PythonFunction(
            self, "NewsApiLambda",
            entry="../fastapi_app",  # path to your FastAPI backend source
            index="app.py",
            handler="handler",
            runtime=_lambda.Runtime.PYTHON_3_9,
            timeout=Duration.seconds(30),
            memory_size=1024,
            environment={
                "API_KEY": "69e3a34cd10c5aecb334fd70d56c83c5",
                "S3_BUCKET_NAME": audio_bucket.bucket_name,
                "DYNAMODB_TABLE_NAME": news_table.table_name,
                "SQS_QUEUE_URL": audio_queue.queue_url,
                "SNS_TOPIC_ARN": notification_topic.topic_arn,
                "TRANSFORMERS_CACHE": "/tmp/huggingface_cache",
            }
        )

        # Lambda function for audio processing
        audio_processor_lambda = lambda_python.PythonFunction(
            self, "AudioProcessorLambda",
            entry="../audio_processor",  # path to your audio processor code
            index="processor.py",
            handler="lambda_handler",
            runtime=_lambda.Runtime.PYTHON_3_9,
            timeout=Duration.seconds(60),
            memory_size=2048,
            environment={
                "S3_BUCKET_NAME": audio_bucket.bucket_name,
                "DYNAMODB_TABLE_NAME": news_table.table_name,
                "SNS_TOPIC_ARN": notification_topic.topic_arn,
                "TRANSFORMERS_CACHE": "/tmp/huggingface_cache",
            }
        )

        # Grant necessary permissions
        audio_bucket.grant_read_write(api_lambda)
        audio_bucket.grant_read_write(audio_processor_lambda)
        news_table.grant_read_write_data(api_lambda)
        news_table.grant_read_write_data(audio_processor_lambda)
        audio_queue.grant_send_messages(api_lambda)
        audio_queue.grant_consume_messages(audio_processor_lambda)
        notification_topic.grant_publish(api_lambda)
        notification_topic.grant_publish(audio_processor_lambda)

        # Connect SQS queue as event source for audio lambda
        audio_processor_lambda.add_event_source(lambda_events.SqsEventSource(audio_queue))

        # API Gateway exposing the API lambda
        api = apigw.LambdaRestApi(
            self, "NewsApiGateway",
            handler=api_lambda,
            proxy=True,
            default_cors_preflight_options=apigw.CorsOptions(
                allow_origins=apigw.Cors.ALL_ORIGINS,
                allow_methods=apigw.Cors.ALL_METHODS
            )
        )

        # Frontend hosting bucket
        frontend_bucket = s3.Bucket(self, "FrontendBucket",
                                   removal_policy=RemovalPolicy.DESTROY,
                                   auto_delete_objects=True)

        # Deploy frontend build contents to S3
        s3deploy.BucketDeployment(self, "DeployFrontend",
                                  sources=[s3deploy.Source.asset(os.path.join(os.path.dirname(__file__), "../newsmate-frontend/dist"))],
                                  destination_bucket=frontend_bucket,
                                  prune=True)

        # VPC and security group for EC2 frontend hosting
        vpc = ec2.Vpc.from_lookup(self, "DefaultVPC", is_default=True)

        frontend_sg = ec2.SecurityGroup(self, "FrontendSG", vpc=vpc,
                                       description="Allow HTTP and SSH inbound",
                                       allow_all_outbound=True)
        frontend_sg.add_ingress_rule(ec2.Peer.any_ipv4(), ec2.Port.tcp(80), "Allow HTTP")
        frontend_sg.add_ingress_rule(ec2.Peer.any_ipv4(), ec2.Port.tcp(22), "Allow SSH")

        # EC2 IAM Role
        ec2_role = iam.Role(self, "EC2S3ReadRole",
                           assumed_by=iam.ServicePrincipal("ec2.amazonaws.com"))
        ec2_role.add_managed_policy(iam.ManagedPolicy.from_aws_managed_policy_name("AmazonS3ReadOnlyAccess"))
        ec2_role.add_managed_policy(iam.ManagedPolicy.from_aws_managed_policy_name("AmazonSSMManagedInstanceCore"))

        ec2_role.add_to_policy(iam.PolicyStatement(
            actions=["s3:ListBucket", "s3:GetObject"],
            resources=[
                "arn:aws:s3:::newsserverlessstack-frontendbucketefe2e19c-irtwt3rwxuop",
                "arn:aws:s3:::newsserverlessstack-frontendbucketefe2e19c-irtwt3rwxuop/*"
            ]
        ))

        # User data script to sync frontend content from S3 and run Apache
        user_data_script = f"""#!/bin/bash
yum update -y
yum install -y httpd aws-cli
systemctl start httpd
systemctl enable httpd
aws s3 sync s3://{frontend_bucket.bucket_name} /var/www/html
chown -R apache:apache /var/www/html
"""

        # EC2 instance hosting the frontend app
        ec2_instance = ec2.Instance(self, "FrontendEC2",
                                    instance_type=ec2.InstanceType("t3.micro"),
                                    machine_image=ec2.MachineImage.latest_amazon_linux(),
                                    vpc=vpc,
                                    role=ec2_role,
                                    security_group=frontend_sg,
                                    user_data=ec2.UserData.custom(user_data_script),
                                    key_name="div"  # Replace with your EC2 keypair name
                                    )

        # Outputs for important endpoints and resources
        CfnOutput(self, "APIUrl", value=api.url)
        CfnOutput(self, "AudioBucketName", value=audio_bucket.bucket_name)
        CfnOutput(self, "DynamoDBTableName", value=news_table.table_name)
        CfnOutput(self, "SQSQueueUrl", value=audio_queue.queue_url)
        CfnOutput(self, "SNSTopicArn", value=notification_topic.topic_arn)
        CfnOutput(self, "FrontendEC2PublicDNS", value=ec2_instance.instance_public_dns_name)
