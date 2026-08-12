import aws_cdk as cdk
from news_serverless_stack import NewsServerlessStack

app = cdk.App()

env = cdk.Environment(
    account="533284743658",
    region="ap-south-1"
)

NewsServerlessStack(app, "NewsServerlessStack", env=env)
app.synth()
