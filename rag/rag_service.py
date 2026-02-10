from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_core.output_parsers import StrOutputParser
from langchain_core.runnables import RunnablePassthrough, Runnable
from langchain_core.messages import HumanMessage, AIMessage, BaseMessage
from langchain_core.retrievers import RetrieverOutputLike
from langchain_core.vectorstores import VectorStoreRetriever
from langchain_core.documents import Document
from langchain_classic.chains.history_aware_retriever import create_history_aware_retriever
from langchain_classic.chains.combine_documents import create_stuff_documents_chain
from langchain_classic.chains.retrieval import create_retrieval_chain
from typing import List, Dict, Any, Optional
from embedder.document_processor import DocumentProcessor
from langchain_community.chat_models import ChatLiteLLM

from rag.serializer import ConversationRagResponse


class ConversationalRAG:
    """
    Handles conversational RAG with chat history and context awareness.
    
    This class provides two RAG modes:
    1. Simple RAG: Direct question-answering without chat history
    2. Conversational RAG: Context-aware responses using chat history
    """
    
    def __init__(
        self,
        document_processor: DocumentProcessor,
        model_name: str = "gpt-4o-mini",
        temperature: float = 0.7,
        top_k_results: int = 2
    ) -> None:
        """
        Initialize conversational RAG system.
        
        Args:
            document_processor: DocumentProcessor instance with vector store
            model_name: LiteLLM model name (supports OpenAI, Anthropic, etc.)
            temperature: Model temperature for generation (0.0-1.0)
            top_k_results: Number of documents to retrieve per query
        """
        self.document_processor = document_processor
        self.top_k_results = top_k_results
     
        # Initialize LiteLLM with specified model and temperature
        self.llm = ChatLiteLLM(
            model=model_name,
            temperature=temperature
        )
        

    def _get_contextualized_q_prompt(self) -> ChatPromptTemplate:
        """
        Create prompt template for reformulating questions based on chat history.
        
        This prompt helps convert follow-up questions that reference previous context
        into standalone questions that can be understood independently.
        
        Returns:
            ChatPromptTemplate with system message, chat history placeholder, and human input
        """
        contextualize_q_system_prompt = (
            "Given a chat history and the latest user question, which might reference "
            "context in the chat history, formulate a standalone question which can be "
            "understood without the chat history. DO NOT answer the question, just "
            "reformulate it if needed and otherwise return it as is."
        )
        
        contextualize_q_prompt = ChatPromptTemplate.from_messages([
            ("system", contextualize_q_system_prompt),
            MessagesPlaceholder("chat_history"),
            ("human", "{input}")
        ])
        
        return contextualize_q_prompt
    
    def _get_qa_prompt(self) -> ChatPromptTemplate:
        """
        Create prompt template for answering questions with context and history.
        
        Returns:
            ChatPromptTemplate for conversational question-answering
        """
        qa_system_prompt = (
            "You are a helpful AI assistant. Use the following context to answer "
            "the user's question. Provide clear, concise answers without markdown "
            "formatting to reduce formatting stress for the user.\n\n"
            "Context: {context}"
        )
        
        qa_prompt = ChatPromptTemplate.from_messages([
            ("system", qa_system_prompt),
            MessagesPlaceholder(variable_name="chat_history"),
            ("human", "{input}")
        ])
        
        return qa_prompt
    
    def _get_simple_qa_prompts(self, users_prompt: Optional[str] = None) -> ChatPromptTemplate:
        """
        Setup prompt template for simple RAG (without chat history).
        
        Args:
            users_prompt: Optional custom system prompt to override default behavior
            
        Returns:
            ChatPromptTemplate for simple question-answering
            
        Note:
            - users_prompt is embedded immediately when provided
            - {context} and {question} are filled dynamically at invocation time
        """
        if users_prompt:
            # Custom prompt: user_prompt is baked in, context and question are variables
            simple_qa_template = f"""{users_prompt}

{{context}}

Question: {{question}}

Answer: 
"""
        else:
            # Default prompt for simple Q&A
            simple_qa_template = """Answer the question based on the following context. Return answers without 
markdown formatting to reduce formatting stress for the user:

{context}

Question: {question}

Answer: 
"""
        
        simple_qa_prompt = ChatPromptTemplate.from_template(
            simple_qa_template
        )
        return simple_qa_prompt
    
        
    def _history_aware_retriever(
        self, 
        vector_retriever: VectorStoreRetriever, 
        llm: ChatLiteLLM, 
        contextualize_q_prompt: ChatPromptTemplate
    ) -> RetrieverOutputLike:
        """
        Create a retriever that reformulates queries based on chat history.
        
        Args:
            vector_retriever: Base vector store retriever
            llm: Language model for query reformulation
            contextualize_q_prompt: Prompt template for contextualizing questions
            
        Returns:
            History-aware retriever that can handle follow-up questions
        """
        history_aware_retriever = create_history_aware_retriever(
            llm=llm,
            retriever=vector_retriever,
            prompt=contextualize_q_prompt
        )
        
        return history_aware_retriever
    
    
    def _qa_chain(
        self, 
        llm: ChatLiteLLM, 
        qa_prompt: ChatPromptTemplate
    ) -> Runnable[Dict[str, Any], Any]:
        """
        Create a chain for answering questions using retrieved documents.
        
        Args:
            llm: Language model for answer generation
            qa_prompt: Prompt template for question-answering
            
        Returns:
            Runnable chain that combines documents and generates answers
        """
        question_answer_chain = create_stuff_documents_chain(
            llm=llm,
            prompt=qa_prompt,
            output_parser=StrOutputParser()
        )
        
        return question_answer_chain
    
    
    def _create_retrieval_rag_chain(
        self, 
        history_aware_retriever: RetrieverOutputLike, 
        qa_chain: Runnable[Dict[str, Any], Any]
    ) -> Runnable:
        """
        Create complete RAG chain combining retrieval and question-answering.
        
        Args:
            history_aware_retriever: Retriever that handles chat history
            qa_chain: Question-answering chain
            
        Returns:
            Complete RAG chain for conversational question-answering
        """
        rag_chain = create_retrieval_chain(
            history_aware_retriever,
            qa_chain
        )
        
        return rag_chain
    
    def _simple_rag_chain(
        self, 
        retriever: VectorStoreRetriever, 
        llm: ChatLiteLLM, 
        simple_qa_prompt: ChatPromptTemplate
    ) -> Runnable:
        """
        Create a simple RAG chain without chat history support.
        
        This chain:
        1. Retrieves relevant documents based on the question
        2. Formats documents into context string
        3. Generates answer using LLM with prompt template
        
        Args:
            retriever: Vector store retriever for document retrieval
            llm: Language model for answer generation
            simple_qa_prompt: Prompt template (with user_prompt already embedded)
            
        Returns:
            Runnable chain that takes a question string and returns an answer string
        """
        simple_rag_chain = (
            {
                "context": retriever | self._format_documents,
                "question": RunnablePassthrough()
            }
            | simple_qa_prompt
            | llm
            | StrOutputParser()
        )
        
        return simple_rag_chain
        
    
    def _get_retriever_from_vector(self, user_id: str) -> VectorStoreRetriever:
        """
        Get a vector store retriever filtered by user_id.
        
        Args:
            user_id: User identifier for filtering documents
            
        Returns:
            VectorStoreRetriever configured with user-specific filtering
        """
        vector_store = self.document_processor.get_vector_store()
      
        return vector_store.as_retriever(
            search_kwargs={
                "k": self.top_k_results, 
                "filter": {
                    "must": [
                        {"key": "metadata.user_id", "match": {"value": user_id}},
                    ]
                }
            }
        )
    
    @staticmethod
    def _format_documents(docs: List[Document]) -> str:
        """
        Format retrieved documents into a single context string.
        
        Args:
            docs: List of retrieved Document objects
            
        Returns:
            Concatenated string of document contents separated by double newlines
        """
        return "\n\n".join(doc.page_content for doc in docs)
    
    def query(
        self,
        user_id: str, 
        question: str, 
        chat_history: List[BaseMessage] = [], 
        user_prompt: Optional[str] = None
    ) -> ConversationRagResponse:
        """
        Query the RAG system with automatic mode selection.
        
        Behavior:
        - If chat_history is provided: Uses conversational RAG with history awareness
        - If chat_history is empty: Uses simple RAG without history
        
        Args:
            user_id: User identifier for document filtering
            question: User's question to answer
            chat_history: List of previous messages (HumanMessage/AIMessage objects)
            user_prompt: Optional custom system prompt (only used in simple RAG mode)
            
        Returns:
            Dictionary containing:
                - answer: Generated answer string
                - question: Original question
                - source_documents: Retrieved documents (only in conversational mode)
                
        Side Effects:
            Appends the current question and answer to chat_history
        """
        retriever = self._get_retriever_from_vector(user_id=user_id)
        
        if chat_history:
            # === Conversational RAG Mode (with history) ===
            
            # Create history-aware retriever that reformulates queries
            history_retriever = self._history_aware_retriever(
                vector_retriever=retriever, 
                llm=self.llm, 
                contextualize_q_prompt=self._get_contextualized_q_prompt()
            )
    
            # Create question-answer chain
            qa_chain = self._qa_chain(
                llm=self.llm, 
                qa_prompt=self._get_qa_prompt()
            )
            
            # Combine into complete RAG chain with history
            rag_chain = self._create_retrieval_rag_chain(
                history_aware_retriever=history_retriever, 
                qa_chain=qa_chain
            )
      
            # Invoke with input and chat history
            response = rag_chain.invoke({
                "input": question,
                "chat_history": chat_history
            })
            answer = response.get("answer", "")
            
          
            return  ConversationRagResponse (
                answer=answer,
                question = question
                
                )
        else:
            # === Simple RAG Mode (without history) ===
            
            # Create prompt template with optional custom user_prompt
            simple_qa_prompt = self._get_simple_qa_prompts(users_prompt=user_prompt)
            
            # Create simple RAG chain
            simple_rag_chain = self._simple_rag_chain(
                retriever=retriever,
                llm=self.llm, 
                simple_qa_prompt=simple_qa_prompt
            )
            
            # Invoke with question string directly
            answer = simple_rag_chain.invoke(question)
            

            return  ConversationRagResponse (
                answer=answer,
                question = question
                
                )
    
    def retrieve_documents(self, user_id: str, query: str) -> List[Document]:
        """
        Retrieve relevant documents without generating an answer.
        
        Useful for:
        - Previewing what context will be used
        - Debugging retrieval quality
        - Building custom chains
        
        Args:
            user_id: User identifier for document filtering
            query: Search query string
            
        Returns:
            List of retrieved Document objects
        """
        retriever = self._get_retriever_from_vector(user_id=user_id)
        return retriever.invoke(query)