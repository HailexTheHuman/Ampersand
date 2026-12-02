import json
from sklearn.feature_extraction.text import HashingVectorizer
from sklearn.linear_model import SGDClassifier
import joblib
import numpy as np
from s3fs import S3FileSystem as fs

def response(code, body):
    return {
        "statusCode": code,
        "headers": {
            "Content-Type": "application/json",
            "Access-Control-Allow-Origin": "*"
        },
        "body": json.dumps(body),
        "isBase64Encoded": False
    }


def train_model(event, context):
    body = json.loads(event['body'])
    transfer_learning = body.get('transfer_learning', False)
    model_path = body.get('model_path')
    author_notes_pairs = body.get('author_notes_pairs')
    if transfer_learning and model_path:
        # old_classifier = load_model(model_path)
        classifier = None
        # logger.info(f"loading model from {model_path}/model.pkl")
        # with fs().open(f"{model_path}/model.pkl", "rb") as f:
        # with fs().open(f"{S3BucketName}/{model_path}/model.pkl", "rb") as f:
        with fs().open(f"alter-classifiers-672791231237-us-east-1-an/base_classifier/model.pkl", "rb") as f:
            classifier = joblib.load(f)
    else:
        classifier = SGDClassifier(warm_start=False, loss='modified_huber')
    vectorizer = HashingVectorizer()
    corpus = []
    documents_term_matrixes = []
    authors_per_document = []
    authors = []
    for author, text in author_notes_pairs:
        corpus.append(text.lower())
        authors_per_document.append(author)
        authors.append(author)
    documents_term_matrixes = vectorizer.transform(corpus)
    if transfer_learning and model_path:
        classifier.coef_ = classifier.coef_.astype(np.float32)
        not_old = False
        old_coef = classifier.coef_
        classes = []
        new_class_amount = 0
        for author in authors_per_document:
            if author not in classifier.classes_ and author not in classes:
                classes.append(author)
                new_class_amount += 1
            elif author not in classes:
                classes.append(author)
        old_intercept = classifier.intercept_
        new_intercept = old_intercept
        if new_class_amount > 0:
            if new_class_amount > len(classifier.classes_):
                new_coef = np.concatenate([old_coef, np.zeros((new_class_amount-old_coef.shape[0], old_coef.shape[1]))])
                new_intercept = np.concatenate([new_intercept, np.zeros(new_class_amount-old_intercept.shape[0])])
                not_old = True
            elif new_class_amount == len(classifier.classes_) and new_class_amount == len(classes):
                not_old = False
            elif new_class_amount < len(classifier.classes_):
                new_coef = old_coef[:new_class_amount]
                new_intercept = old_intercept[:new_class_amount]
                not_old = True
        elif len(classes) != len(classifier.classes_):
            # logger.info(f"classes {classes}")
            new_coef = old_coef[:len(classes)]
            new_intercept = old_intercept[:len(classes)]
            not_old = True
        if not_old:
            del old_coef
            del old_intercept
            del classifier
            classifier = SGDClassifier(warm_start=True, loss='modified_huber')
            classifier.fit(documents_term_matrixes, authors_per_document, coef_init=new_coef, intercept_init=new_intercept)
        else:
            del classifier
            classifier = SGDClassifier(warm_start=True, loss='modified_huber')
            classifier.fit(documents_term_matrixes, authors_per_document, coef_init=old_coef, intercept_init=old_intercept)
    else:
        classifier.fit(documents_term_matrixes, authors_per_document)
    with fs().open(f"{model_path}/temp_model.pkl", "wb") as f:
        joblib.dump(classifier, f)
    return response(200, {"message": "Model trained successfully"})