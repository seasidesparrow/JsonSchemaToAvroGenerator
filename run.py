import argparse
import os
import requests
import subprocess
import jsontoavro.generate_avro
import jsontoavro.schema_crawler
from SciXPipelineUtils.utils import load_config
import logging

proj_home = os.path.realpath(os.path.dirname(__file__))
conf = load_config(proj_home=proj_home, app_name="jsontoavro")
logger = logging.getLogger(__name__)


#Name of the ingest data model repo
repo_owner = conf.get("REPO_OWNER", "adsabs")
repo_name = conf.get("REPO_NAME", "ingest_data_model")
repo_host = conf.get("REPO_HOST", "github.com")

clone_url = "https://%s/%s/%s.git" % (repo_host, repo_owner, repo_name)


def get_arguments():

    parser = argparse.ArgumentParser(description="Command line options.")

    parser.add_argument("-o",
                        "--output-avro",
                        dest="avro_file",
                        action="store",
                        default=None,
                        help="Name of target output AVRO schema file")

    parser.add_argument("-n",
                        "--repo-name",
                        dest="repo_name",
                        action="store",
                        default=None,
                        help="Name of repository containing a jsonschema object.")

    parser.add_argument("-w",
                        "--repo-owner",
                        dest="repo_owner",
                        action="store",
                        default=None,
                        help="Owner of repository containing a jsonschema object.")

    parser.add_argument("-g",
                        "--repo_host",
                        dest="repo_host",
                        action="store",
                        default="github.com",
                        help="Repository host; default==github.com")

    parser.add_argument("-p",
                        "--purge-after",
                        dest="purge",
                        action="store_true",
                        default=False,
                        help="Purge repos/build files after generating AVRO schema.")

    parser.add_argument("-x",
                        "--no-git",
                        dest="no_git",
                        action="store_true",
                        default=False,
                        help="Do not fetch jsonschema repo; only files on disk")

    return parser.parse_args()
                     
def provision_from_git(repo_host=None, repo_name=None, repo_owner=None, working_path=None):
    if repo_host and repo_name and repo_owner and working_path:
        api_url = "https://api.%s/%s/%s/releases/latest" % (repo_host, repo_owner, repo_name)
        data_model_url = "https://%s/%s/%s.git" % (repo_host, repo_owner, repo_name)
        # get latest version
        api_response = requests.get(api_url)
        version = api_response.json().get("tag_name", None)
        if not version:
            version = "main"

        # git process
        schema_dir = os.path.join(working_path, repo_name)
        if os.path.exists(schema_dir):
            os.chdir(schema_dir)
            ret_val = subprocess.run(["git", "pull", "origin", "main"], capture_output=True)
            if ret_val.returncode == 0:
                ret_val = subprocess.run(["git", "checkout", version], capture_output=True)
        else:
            os.chdir(working_path)
            ret_val = subprocess.run(["git", "clone", "--branch", version, data_model_url], capture_output=True)

        return ret_val
    else:
        raise Exception("Unable to clone schema repository from remote host!")

def main():
    try:
        args=get_arguments()

        path = os.path.dirname(__file__)

        working_path = os.path.join(path, conf.get("WORKING_DIR", "tmp/"))
        if not os.path.exists(working_path):
            os.mkdir(working_path)

        output_path = os.path.join(path, conf.get("OUTPUT_DIR", "output/"))
        print("what the hell? %s" % output_path)
        if not os.path.exists(output_path):
            os.mkdir(output_path)

        # specify where AVRO schema will be output
        if args.avro_file:
            avro_file = args.avro_file
        else:
            avro_file = os.path.join(output_path, conf.get("AVRO_FILE", "avro.avsc"))

        if args.repo_name:
            repo_name = args.repo_name
        else:
            repo_name = conf.get("REPO_NAME", None)

        if args.repo_owner:
            repo_owner = args.repo_owner
        else:
            repo_owner = conf.get("REPO_OWNER", None)

        if args.repo_host:
            repo_host = args.repo_host
        else:
            repo_host = conf.get("REPO_HOST", None)

        if not args.no_git:
            ret_val = provision_from_git(repo_host=repo_host,
                                         repo_name=repo_name,
                                         repo_owner=repo_owner,
                                         working_path=working_path)


            if ret_val.returncode == 0:
                schema_dir = os.path.join(working_path, repo_name, "affil_schema")
                version="VERSION_STRING"
                #initialize json schema crawler
                crawler = jsontoavro.schema_crawler.Crawler(schema_dir=schema_dir, output_dir=output_path, base_schema_file='AugmentedAffil.json')
                #initialize avro schema generator
                generator = jsontoavro.generate_avro.AvroGenerator(version=version, json_file=os.path.join(output_path, "full_schema.json"), avro_file=avro_file)
                #crawl the json schema and save it to file
                crawler.crawl()
                #generate the avro schema and csave it to file
                generator.generate()
            else:
                print(f"git repo action: {ret_val.args}")

        if not os.path.exists(os.path.join(working_path, repo_name)):
            logger.error("You don't have a target schema directory! %s" % os.path.join(working_path, repo_name))

    except Exception as err:
        logger.error("Failed to generate AVRO schema: %s" % err)


if __name__ == '__main__':
    main()
