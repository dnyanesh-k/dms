#!/bin/bash

echo "Creating DMS S3 bucket..."

awslocal s3 mb s3://dms-documents

echo "DMS S3 bucket initialization completed."