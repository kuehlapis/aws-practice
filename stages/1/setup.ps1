aws s3 mb s3://files
aws iam create-role --role-name worker-role --assume-role-policy-document file://stages/1/trust.json
aws iam put-role-policy --role-name worker-role --policy-name worker-s3 --policy-document file://stages/1/policy-worker.json