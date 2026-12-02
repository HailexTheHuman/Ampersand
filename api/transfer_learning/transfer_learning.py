import json
import requests
import joblib
import s3fs

import logging
logger = logging.getLogger()
logger.setLevel(logging.INFO)

def response(code, body):
    return {
        "statusCode": code,
        "headers": {
            "Content-Type": "application/json",
            "Access-Control-Allow-Origin": "*"
        },
        "body": json.dumps(body)
    }

def transfer_learning(event, context):
    # authors_corpus: zip, user_id: int, username: str, notes_amount: int, old_f1: float, old_accuracy: float
    event_body = event['body']
    logger.info(f"transfer_learning event body: {event_body}")
    event_body_json = json.loads(event_body)
    try:
        authors_corpus = event_body_json.get("author_notes_pairs")
    except Exception as e:
        logger.error(f"no author_notes_pairs found: {e}")
    try:
        user_id = event_body_json.get("user_id")
    except Exception as e:
        logger.error(f"no user_id found: {e}")
    try:
        username = event_body_json.get("username")
    except Exception as e:
        logger.error(f"no username found: {e}")
    try:
        notes_amount = len(authors_corpus)
    except Exception as e:
        logger.error(f"no notes_amount found: {e}")
    try:
        old_f1 = event_body_json.get("old_f1")
        logger.info(f"old_f1: {old_f1}")
    except Exception as e:
        logger.error(f"no old_f1 found: {e}")
    try:
        old_accuracy = event_body_json.get("old_accuracy")
        logger.info(f"old_accuracy: {old_accuracy}")
    except Exception as e:
        logger.error(f"no old_accuracy found: {e}")
    logger.info("transfering")
    import random
    test_authors = []
    test_notes = []
    train_authors = []
    train_notes = []
    for author, note in authors_corpus:
        if author not in train_authors:
            train_authors.append(author)
            train_notes.append(note)
        elif random.randint(0, 10) > 7:
            test_authors.append(author)
            test_notes.append(note)
        else:
            train_authors.append(author)
            train_notes.append(note)
    for author in test_authors:
        if author not in train_authors:
            logger.info(f"training data missing author {author}")
    train_author_notes = zip(train_authors, train_notes)
    model = None
    try:
        # model = train_model(author_notes_pairs=train_author_notes, transfer_learning=True, model_path='./models/base_classifier')
        train_response = requests.post("https://z0x5iyn8v6.execute-api.us-east-2.amazonaws.com/Prod/train_model", json={
            "author_notes_pairs": list(train_author_notes),
            "transfer_learning": True,
            "model_path": "alter-classifiers-672791231237-us-east-1-an/base_classifier"
        })
        if train_response.status_code != 200:
            raise Exception(f"Training model failed status code: {train_response.status_code}, response: {train_response.text}")
        # raise NotImplementedError("Training model fetch not implement")
    except Exception as e:
        logger.error(f"error trying to train: {e}")
    test_author_notes = zip(test_authors, test_notes)
    try:
        # f1, score = test_model(model, author_note_pairs=test_author_notes)
        test_response = requests.post("https://z0x5iyn8v6.execute-api.us-east-2.amazonaws.com/Prod/test_model", json={
            "author_note_pairs": list(test_author_notes),
            "model_path": "alter-classifiers-672791231237-us-east-1-an/models/base_classifier"
            # "model": train_response.json().get("model")
        })
        if test_response.status_code != 200:
            raise Exception(f"Testing model failed status code: {test_response.status_code}, response: {test_response.text}")
        # raise NotImplementedError("Testing model fetch not implemented")
    except Exception as e:
        logger.error(f"error trying to test: {e}")
    f1 = test_response.json().get("f1")
    score = test_response.json().get("score")
    # if f1 > 0.65 and score > 0.65:
    if f1 > 0 and score > 0:
        if f1 > old_f1 and score >old_accuracy:
            path = f'alter-classifiers-672791231237-us-east-1-an/'
            # save_model(model, model_path=path)
            fs = s3fs.S3FileSystem()
            fs.makedirs(path, exist_ok=True)
            # load temp model from S3
            with fs.open(f"{path}/base_classifier/temp_model.pkl", "rb") as f:
                model = joblib.load(f)
            # save permanent model to S3
            with fs.open(f"{path}/{username}/model.pkl", "wb") as f:
                joblib.dump(model, f)
            # fs.put(f"{path}/model.pkl", f"{path}/model.pkl")
            # raise NotImplementedError("Saving model to database fetch not implemented")
            # save_model_to_database(user_id, path, notes_amount)
            save_response = requests.post("https://z0x5iyn8v6.execute-api.us-east-2.amazonaws.com/Prod/save_model_to_database", json={
                "user_id": user_id,
                "path": path,
                "notes_amount": notes_amount
            })
            if save_response.status_code != 200:
                raise Exception(f"Saving model to database failed, status code: {save_response.status_code}, response: {save_response.text}")
            # raise NotImplementedError("Saving model to database fetch not implemented")