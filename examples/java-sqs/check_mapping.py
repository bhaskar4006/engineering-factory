"""Optional local SAM transform of this exercise's event fragment. Never submits a stack."""
from copy import deepcopy
import os
from pathlib import Path

# Keep this stand-alone exercise independent of profiles, credentials and metadata.
if __name__ == "__main__":
    for name in tuple(os.environ):
        if name.startswith("AWS_"):
            del os.environ[name]
    os.environ.update(AWS_EC2_METADATA_DISABLED="true", AWS_CONFIG_FILE=os.devnull,
                      AWS_SHARED_CREDENTIALS_FILE=os.devnull, BOTO_CONFIG=os.devnull)

try:
    import yaml
    from boto3 import Session
    from samtranslator.model.exceptions import InvalidDocumentException
    from samtranslator.parser.parser import Parser
    from samtranslator.translator.translator import Translator
except ImportError:
    raise SystemExit("Use the optional AWS SAM translator environment described in the Java exercise.")


def mapping(fragment):
    # Placeholder URI, role parameter and queue exist only to give the translator a function.
    template = {
        "Transform": "AWS::Serverless-2016-10-31",
        "Parameters": {"ExecutionRole": {"Type": "String"}},
        "Resources": {
            "OrdersQueue": {"Type": "AWS::SQS::Queue"},
            "OrdersHandler": {
                "Type": "AWS::Serverless::Function",
                "Properties": {
                    "Runtime": "java17",
                    "Handler": "example.Orders::handleRequest",
                    "CodeUri": "s3://example-placeholder/orders.zip",
                    "Role": {"Ref": "ExecutionRole"},
                    **deepcopy(fragment),
                },
            },
        },
    }
    translator = Translator({}, Parser(), boto_session=Session(region_name="us-east-1"))
    try:
        resources = translator.translate(template, {})["Resources"].values()
    finally:
        # Clear the translator's local counters using its built-in dummy publisher.
        translator.metrics.publish()
    event, = [r["Properties"] for r in resources if r["Type"] == "AWS::Lambda::EventSourceMapping"]
    if event.get("BatchSize") != 3 or event.get("EventSourceArn") != {"Fn::GetAtt": ["OrdersQueue", "Arn"]}:
        raise ValueError("Check the batch size and queue in the generated mapping.")
    return event.get("FunctionResponseTypes")


def check():
    source = yaml.safe_load(Path(__file__).with_name("template.yaml").read_text(encoding="utf-8"))
    if mapping(source) != ["ReportBatchItemFailures"]:
        raise ValueError("The generated mapping does not enable partial failure reporting.")
    print("PASS  Event mapping reports individual failures.")
    without = deepcopy(source)
    del without["Events"]["Orders"]["Properties"]["FunctionResponseTypes"]
    if mapping(without) is not None:
        raise ValueError("The missing-setting control unexpectedly reported a response type.")
    print("PASS  Removing the setting also removes it from the generated mapping.")


if __name__ == "__main__":
    try:
        check()
    except (ValueError, KeyError, TypeError, OSError, yaml.YAMLError, InvalidDocumentException) as exc:
        raise SystemExit(f"Mapping check failed. {exc}") from None
