
import { useState } from 'react';

import type { FormEvent } from 'react';

import { useNavigate } from 'react-router-dom';

import axios from 'axios';

import {
  SquarePlus,
  ArrowRight,
  Info,
  LoaderCircle
} from 'lucide-react';

import projectService from '../../services/projectService';

import { useProjectStore } from '../../store/projectStore';


export default function CreateDemo() {

  const navigate = useNavigate();

  const setActiveProject = useProjectStore(
    (state) => state.setActiveProject
  );

  const [name, setName] = useState('');

  const [description, setDescription] =
    useState('');

  const [loading, setLoading] =
    useState(false);

  const [error, setError] =
    useState('');


  const handleSubmit = async (
    event: FormEvent<HTMLFormElement>
  ) => {

    event.preventDefault();

    if (loading) return;

    setError('');

    if (!name.trim()) {

      setError('Project name is required.');

      return;
    }

    try {

      setLoading(true);

      const project = await projectService.create({

        name: name.trim(),

        description: description.trim()

      });

      setActiveProject(project);

      navigate(
        `/domain-selection?projectId=${project.id}`
      );

    } catch (error) {

      if (axios.isAxiosError(error)) {

        const detail =
          error.response?.data?.detail;

        setError(
          typeof detail === 'string'
            ? detail
            : 'Unable to create project. Please try again.'
        );

      } else {

        setError(
          'An unexpected error occurred.'
        );
      }

    } finally {

      setLoading(false);
    }
  };


  return (

    <div className="create-demo-page">

      <div className="demo-heading">

        <SquarePlus
          size={32}
          color="#60a5fa"
        />

        <div>

          <h1>Create Demo</h1>

          <p className="muted">
            Create a new industrial vision
            inspection project.
          </p>

        </div>

      </div>


      <div className="demo-stepper">

        <div className="demo-step active">

          <span>1</span>

          Project Details

        </div>

        <div className="step-line" />

        <div className="demo-step">

          <span>2</span>

          Domain Selection

        </div>

        <div className="step-line" />

        <div className="demo-step">

          <span>3</span>

          Inspection Setup

        </div>

      </div>


      <form
        className="demo-form"
        onSubmit={handleSubmit}
      >

        <div className="demo-form-heading">

          <h2>Project Information</h2>

          <p className="muted">
            Provide basic information about
            your inspection project.
          </p>

        </div>


        <div className="form-field">

          <label htmlFor="project-name">

            Project Name
            <span className="required"> *</span>

          </label>

          <input
            id="project-name"
            type="text"
            placeholder="e.g. Automotive Serial Number Inspection"
            value={name}
            maxLength={100}
            onChange={(event) =>
              setName(event.target.value)
            }
            disabled={loading}
            required
          />

          <span className="character-count">

            {name.length}/100

          </span>

        </div>


        <div className="form-field">

          <label htmlFor="project-description">

            Project Description

          </label>

          <textarea
            id="project-description"
            placeholder="Describe your inspection requirements..."
            value={description}
            maxLength={1000}
            rows={5}
            onChange={(event) =>
              setDescription(event.target.value)
            }
            disabled={loading}
          />

          <span className="character-count">

            {description.length}/1000

          </span>

        </div>


        <div className="demo-info">

          <Info size={20} />

          <p>

            Your project will be saved as a draft.
            Configure the inspection domain,
            AI models and hardware in the
            following steps.

          </p>

        </div>


        {error && (

          <div
            className="demo-error"
            role="alert"
          >

            {error}

          </div>

        )}


        <div className="demo-form-actions">

          <button
            type="button"
            className="secondary-button"
            onClick={() => navigate('/')}
            disabled={loading}
          >

            Cancel

          </button>


          <button
            type="submit"
            className="primary-button"
            disabled={loading || !name.trim()}
          >

            {loading ? (

              <>

                <LoaderCircle
                  size={18}
                  className="loading-spinner"
                />

                Creating Project...

              </>

            ) : (

              <>

                Continue to Domain Selection

                <ArrowRight size={18} />

              </>

            )}

          </button>

        </div>

      </form>

    </div>
  );
}
